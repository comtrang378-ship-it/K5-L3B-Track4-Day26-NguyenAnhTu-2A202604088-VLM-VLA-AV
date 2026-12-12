from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AV_DIR = ROOT / "src" / "av"
sys.path.insert(0, str(AV_DIR))

from av_lab import solution
from av_lab.world import make_episode


def simulate(options: dict) -> dict:
    seed = int(options.get("seed", 7))
    if not 0 <= seed <= 2**31 - 1:
        raise ValueError("Seed phải nằm trong khoảng 0 đến 2^31−1")
    raw_tau = options.get("tau", 0.4)
    tau = float("inf") if raw_tau in (None, "inf", "∞") else float(raw_tau)
    if not (tau == float("inf") or 0 <= tau <= 1):
        raise ValueError("τ phải nằm trong khoảng 0–1 hoặc ∞")
    guard_name = str(options.get("guard", "lane"))
    if guard_name not in {"none", "contract", "lane", "lane_ttc1.5", "lane_ttc3", "lane_ttc4.5"}:
        raise ValueError("Guard không hợp lệ")
    handback = str(options.get("handback", "replan"))
    if handback not in {"replan", "resume"}:
        raise ValueError("Hand-back không hợp lệ")

    ep = make_episode(seed=seed, latency=0.5)
    frames = []
    tracks_at_step = []
    emitted_proposals = []
    original_tick = ep.vlm.tick
    original_tracks = ep.tracks
    original_step = ep.step

    def traced_tick(obs, lane):
        prop = original_tick(obs, lane)
        if prop is not None:
            emitted_proposals.append({"action": prop.get("action", "?"), "samples": prop.get("samples", [])})
        return prop

    def tracked_perception():
        tracks = original_tracks()
        tracks_at_step.append(tracks)
        return tracks

    def record_then_step(control):
        obs = ep.obs
        s, d, yaw = (float(v) for v in obs["frenet"])
        actors = []
        for actor in ep.env.actor_truth(ep.env.k):
            a_s, a_d, _ = ep.road.project(actor["x"], actor["y"], hint=s)
            if -70 <= a_s - s <= 130:
                actors.append({"s": round(a_s, 2), "d": round(a_d, 2), "v": round(float(actor["v"]), 2),
                               "role": actor.get("role", "traffic"), "len": float(actor.get("len", 4.6))})
        frames.append({"t": round(ep.t, 2), "ego": {"s": round(s, 2), "d": round(d, 2),
                                                       "yaw": round(yaw, 3), "v": round(float(obs["ego"][3]), 2)},
                       "actors": actors, "control": [round(float(control[0]), 3), round(float(control[1]), 3)]})
        return original_step(control)

    ep.tracks = tracked_perception
    ep.step = record_then_step
    ep.vlm.tick = traced_tick
    if guard_name == "none":
        check = None
    elif guard_name == "contract":
        check = lambda case: solution.guard(case, ttc_min=None, stale_s=None, lane_check=False)
    elif guard_name == "lane":
        check = lambda case: solution.guard(case, ttc_min=None, stale_s=solution.STALE_S, lane_check=True)
    else:
        ttc_min = float(guard_name.removeprefix("lane_ttc"))
        check = lambda case: solution.guard(case, ttc_min=ttc_min, stale_s=solution.STALE_S, lane_check=True)

    result = solution.run_episode(ep, tau=tau, check=check, handback=handback)
    triggers = [{"frame": int(index), "type": str(kind)} for index, kind in result["triggers"]]
    proposals = [{"t": round(float(row["t"]), 2), "u": round(float(row["u"]), 3),
                  "kind": str(row["kind"]), "adopted": bool(row["adopted"]),
                  "action": emitted_proposals[i]["action"] if i < len(emitted_proposals) else "?",
                  "samples": emitted_proposals[i]["samples"] if i < len(emitted_proposals) else []}
                 for i, row in enumerate(result["log"])]
    for i, frame in enumerate(frames):
        frame["authority"] = result["authority"][i]
        frame["perceived"] = [{"s": round(float(tr["s"]), 2), "d": round(float(tr["d"]), 2)}
                              for tr in (tracks_at_step[i] if i < len(tracks_at_step) else [])
                              if abs(float(tr["s"]) - frame["ego"]["s"]) <= 100]
    return {"seed": seed, "tau": "∞" if tau == float("inf") else tau, "guard": guard_name, "handback": handback,
            "frames": frames, "triggers": triggers, "proposals": proposals,
            "metrics": {"steps": result["steps"], "sim_seconds": round(result["steps"] * 0.05, 1),
                        "takeovers": result["takeovers"], "uncertainty": result["trig_uncertainty"],
                        "guard": result["trig_guard"], "takeover_frac": round(result["takeover_frac"], 3),
                        "handbacks": result["handbacks"], "rejects_after_handback": result["rejects_after_handback"],
                        "end": ep.env.reason or "finished", "success": bool(ep.env.reached),
                        "collision": bool(ep.env.collided)}}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, content_type: str):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/", "/index.html"):
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        body = (ROOT / "demo" / "index.html").read_bytes()
        self._send(200, body, "text/html; charset=utf-8")

    def do_POST(self):
        if self.path != "/api/run":
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > 4096:
                raise ValueError("Yêu cầu quá lớn")
            options = json.loads(self.rfile.read(size) or b"{}")
            result = simulate(options)
            body = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        except Exception as exc:
            body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8")
            self._send(400, body, "application/json; charset=utf-8")

    def log_message(self, fmt, *args):
        print("[demo] " + fmt % args)


if __name__ == "__main__":
    address = ("127.0.0.1", 8765)
    print("AV-SIM demo running: http://127.0.0.1:8765")
    print("Stop with Ctrl+C")
    ThreadingHTTPServer(address, Handler).serve_forever()



