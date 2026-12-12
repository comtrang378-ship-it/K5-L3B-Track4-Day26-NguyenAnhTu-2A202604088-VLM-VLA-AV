# AV-SIM episode demo

This demo runs the assignment's AV simulator and supervision loop live. It needs Python, NumPy, and the dependencies already listed in `src/av/requirements.txt`.

From the repository root:

```powershell
python demo/server.py
```

Open <http://127.0.0.1:8765>. Choose the seed, uncertainty threshold, guard, and hand-back method, then click **Chạy mô phỏng**. The run is calculated by `av_lab.world.make_episode()` and `av_lab.solution.run_episode()`; playback shows the resulting actor positions and authority at each 20 Hz frame. Stop the local server with Ctrl+C.

The road view is a top-down Frenet-coordinate rendering of the actual simulator frames. The yellow rings indicate actors in the guard's perceived tracks; vehicles and ego positions come from the episode itself.
