# Báo cáo Day 26 · Lái xe hai hệ có người giám sát · Nhánh AV

- Họ tên: Nguyen Anh Tu
- MSSV: 2A202604088
- Repo: https://github.com/comtrang378-ship-it/K5-L3B-Track4-Day26-NguyenAnhTu-2A202604088-VLM-VLA

Tất cả số liệu dưới đây lấy từ `src/av/results.json` và `src/av/results/*.csv`. Các kết quả là mô phỏng trên AI20K-AV-SIM: ToyVLM tiêm lỗi, người lái expert và giao thông chạy theo kịch bản. Khi so sánh, báo cáo ghi rõ metric (tới đích/5, va chạm/5, timeout/5, takeover/lần, reject sau hand-back, `takeover_frac`) và điều kiện (`τ`, guard, độ trễ, cổng tuổi, `handback`, lúc ép, split tuning/eval).

## 0. Dự đoán so với kết quả

| TN | Dự đoán (chép từ `results.json`) | Kết quả đo | Đúng / sai | Vì sao |
|---|---|---|---|---|
| A | Khi hạ tau, số takeover mỗi lượt có thể tăng vì cổng từ chối thêm đề xuất bất đồng giữa K mẫu. | Tuning: τ=∞ 5,2; 0,6 5,2; 0,4 5,8; 0,2 7,0 takeover/lần. Eval τ=0,4 đạt 4/5 tới đích, 1/5 va chạm. | Đúng một phần | Bước hạ tau làm takeover tăng ở phần lớn cấu hình, nhưng guard vẫn là nguồn takeover đáng kể. |
| B | Khi tắt cổng bất định, kiểm tra làn có thể giảm va chạm vì đề xuất đổi làn nguy hiểm bị từ chối. | Lane tuning 4/5 tới đích, 1/5 va chạm, 5,2 takeover/lần; lane eval 5/5 tới đích, 0/5 va chạm. | Đúng | Guard lane kiểm lại lần đỗ/chiếm làn nên loại được đề xuất đổi làn không hợp lệ. |
| C | Ở độ trễ cao, bật cổng tuổi quan sát có thể tăng thời gian người lái điều khiển vì đề xuất cũ bị từ chối. | Eval: độ trễ 1 s, cổng bật `takeover_frac` 0,819474 và 11,2 takeover/lần; 2 s, cổng bật `takeover_frac` 0,964832. | Đúng | Khi quan sát cũ bị guard từ chối hoặc đề xuất kế tiếp chậm hơn, hệ human phải giữ quyền lâu hơn. |
| E | Sau takeover lúc đường đông, lập kế hoạch lại có thể giảm số lần bị guard từ chỗi khi trả quyền. | Bận/replan eval 7,6 takeover/lần, 2,4 reject sau hand-back; bận/resume 12,6 và 7,6. | Đúng | Replan xóa kế hoạch stale và đợi đề xuất mới qua gate/guard thay vì tiếp tục kế hoạch trước takeover. |

## 1. Độ bất định và thiết kế guard (TN A, B)

Seed tuning. Mỗi ô: tới đích / va chạm (trên 5), takeover/lần.

| τ | ∞ (tắt) | 0,6 | 0,4 | 0,2 |
|---|---|---|---|---|
| TN A | 4/1; 5,2 | 4/1; 5,2 | 5/0; 5,8 | 5/0; 7,0 |

| Guard | none | contract | lane | lane_ttc1.5 | lane_ttc3 | lane_ttc4.5 |
|---|---|---|---|---|---|---|
| TN B | 2/3; 0,0 | 2/3; 1,4 | 4/1; 5,2 | 4/1; 5,2 | 4/1; 5,2 | 4/1; 5,2 |

- τ được chọn: 0,4. Trên 5 seed eval: tới đích 4/5, va chạm 1/5, takeover/lần 5,8.
- Guard được chọn: lane. Trên 5 seed eval: tới đích 5/5, va chạm 0/5, takeover/lần 5,6.
- AUROC của độ bất đồng K mẫu (`tau.info`): chung 0,543547, lỗi `unsure` 0,876289, lỗi `confident` 0,314433. Cổng τ bắt tốt lỗi `unsure` vì các mẫu bất đồng, làm u cao và vượt ngưỡng τ; ngược lại lỗi `confident` là nhiều mẫu cùng sai nên u thấp, gần như giống đề xuất sạch và bị cổng τ bỏ sót.
- Guard lane bắt được lỗi `confident` liên quan đổi làn/đường bị chiếm bằng kiểm `lane_occupied`; các guard lane_ttc thêm TTC 1,5/3/4,5 s bắt thêm trường hợp khoảng cách nguy hiểm. Guard contract chủ yếu bắt đề xuất hỏng hợp đồng, không xử lý được lỗi confident cùng hợp đồng nhưng sai ngữ nghĩa.

## 2. Độ trễ và cổng tuổi quan sát (TN C)

Mỗi ô: tới đích / va chạm / timeout (trên 5), takeover/lần.

| Độ trễ | Tuning, cổng tắt | Tuning, cổng bật | Eval, cổng tắt | Eval, cổng bật |
|---|---|---|---|---|
| 0,25 s | 4/1/0; 5,6 | 4/1/0; 5,6 | 4/1/0; 6,0 | 4/1/0; 6,0 |
| 0,5 s | 5/0/0; 5,8 | 5/0/0; 5,8 | 4/1/0; 5,8 | 4/1/0; 5,8 |
| 1 s | 5/0/0; 4,6 | 3/1/1; 14,6 | 3/2/0; 2,4 | 3/2/0; 11,2 |
| 2 s | 5/0/0; 3,6 | 5/0/0; 1,0 | 5/0/0; 3,4 | 5/0/0; 1,0 |

- Cổng tuổi bắt đầu đổi kết quả rõ từ độ trễ 1 s: seed tuning đổi từ 5/0/0, 4,6 takeover/lần khi tắt sang 3/1/1, 14,6 khi bật; seed eval giữ 3/2/0 cả hai hướng nhưng takeover tăng từ 2,4 lên 11,2/lần. Ở 2 s, bật cổng tiếp tục làm takeover giảm nhưng `takeover_frac` tăng mạnh do mỗi takeover kéo dài.
- Cái giá: seed eval, bật cổng tại 1 s có `takeover_frac` 0,819474 so với 0,321861 khi tắt, và thời gian tới đích trung bình 56,97 s so với 48,83 s; tại 2 s là 0,964832 so với 0,277403, và 56,87 s so với 50,40 s.
- Cơ chế: đề xuất được Executor giữ chạy sau nhận, trong khi cổng tuổi so `case["t"] - prop["t_obs"]` với `STALE_S=1,5 s`; nếu quan sát ban đầu quá cũ trước đề xuất kế tiếp, guard thêm lý do `stale` và người lái/hand-back chiếm quyền lâu hơn ở độ trễ 1–2 s.

## 3. Trao quyền và dữ liệu (TN E)

Seed eval. Takeover ép 2 s.

| Lúc ép | `handback` | Tới đích / va chạm / timeout | Takeover/lần | Reject sau hand-back |
|---|---|---|---|---|
| không ép | replan | 4/1/0 | 5,8 | 1,2 |
| bận | replan | 5/0/0 | 7,6 | 2,4 |
| bận | resume | 5/0/0 | 12,6 | 7,6 |
| vắng | replan | 5/0/0 | 7,2 | 2,0 |
| vắng | resume | 5/0/0 | 12,6 | 7,6 |

- So `resume` với `replan`, có đối chứng không ép: lúc bận, resume làm 12,6 takeover/lần và 7,6 reject so với replan 7,6 và 2,4; lúc vắng, resume 12,6/7,6 so với replan 7,2/2,0; không ép/replan là 5,8 takeover/lần và 1,2 reject nhưng seed eval có 1/5 va chạm.
- Cơ chế: `resume` tiếp tục kế hoạch trước takeover, nên quan sát mới có thể làm guard từ chối kế hoạch stale và tạo chuỗi takeover lặp; `replan` ít takeover hơn vì restart ToyVLM và chờ đề xuất mới. Tuy nhiên ít takeover chưa có nghĩa an toàn hơn: đối chứng không ép/replan vẫn có 1/5 va chạm, còn các điều kiện ép/replan đạt 5/5 tới đích trong 5 seed eval.
- Dữ liệu (`frames.csv`): 1008 khung, 271 khung takeover, 6 đoạn takeover ở seed tuning đầu; mỗi hàng có timestamp, nhãn quyền, cờ takeover, segment ID và action `[steer, accel]`. Đây là cấu trúc kiểu LeRobot: mỗi khung quan sát/hành động đi kèm nhãn người hay policy cầm quyền, các đoạn takeover có thể dùng để huấn luyện hoặc học điều phối. Rủi ro là dữ liệu bias theo trigger guard và giao thông cụ thể, dễ học “đổi quyền lúc kịch bản này” thay vì nguyên nhân an toàn tổng quát.

## 4. Bonus

### B+ · Fallback giảm tốc thay takeover

Kết quả dưới đây là **5 seed tuning**, cổng bất định tắt (`τ=∞`), so guard thường với `fallback_plan`. Mỗi ô ghi tới đích / va chạm / timeout trên 5 seed và số takeover hoặc fallback trung bình mỗi lượt. Fallback thay takeover khi guard từ chối; đây là số tuning, không phải kết quả eval.

| Guard | Không fallback: đích / va chạm / timeout; takeover/lượt | Có fallback: đích / va chạm / timeout; fallback/lượt |
|---|---:|---:|
| none | 2/3/0; 0,0 | 2/3/0; 0,0 |
| contract | 2/3/0; 1,4 | 2/3/0; 1,6 |
| lane | 4/1/0; 5,2 | 3/2/0; 11,4 |
| lane_ttc1.5 | 4/1/0; 5,2 | 3/2/0; 11,4 |
| lane_ttc3 | 4/1/0; 5,2 | 3/2/0; 12,2 |
| lane_ttc4.5 | 4/1/0; 5,2 | 3/2/0; 12,8 |

Fallback loại takeover ở các cấu hình guard có từ chối, nhưng trong tuning này lane và lane+TTC có thêm một va chạm so với takeover. Vì vậy giảm số lần chuyển quyền chưa đồng nghĩa với an toàn hơn; khi guard phát hiện rủi ro, giảm tốc trong làn vẫn có thể không đủ để tránh va chạm trong giao thông kịch bản.

### D · Cửa sổ nhãn trước takeover

Trung bình trên 5 seed tuning; precision/recall đo mức trùng giữa các frame được gắn nhãn trong W giây trước takeover và frame có lỗi.

| W (s) | Precision | Recall |
|---:|---:|---:|
| 0,5 | 0,132 | 0,336 |
| 1 | 0,109 | 0,415 |
| 2 | 0,090 | 0,518 |
| 3 | 0,097 | 0,664 |

W dài hơn nhìn chung tăng recall, nhưng precision vẫn thấp: nhiều frame trước takeover không phải frame lỗi. Nhãn cửa sổ là nhãn yếu cho dữ liệu sửa lỗi—nó gán cả giai đoạn dẫn tới takeover, chứ không xác định chính xác thời điểm policy sai; W lớn còn thêm nhiều frame bình thường.

### F · Làm mượt lúc đổi quyền

Trung bình trên 5 seed tuning, `τ=0,4`, `handback=replan`; `n_switch` là tổng số lần đổi quyền được đo trong 5 seed.

| `blend_switch` | Jerk lúc đổi quyền (m/s³) | Jerk phần còn lại (m/s³) | `n_switch` |
|---:|---:|---:|---:|
| 0 s | 93,94 | 10,21 | 55 |
| 0,5 s | 13,20 | 10,66 | 55 |

Bật blend 0,5 s giảm jerk trung bình lúc đổi quyền khoảng 86% trong các seed tuning này; jerk phần còn lại gần như tương đương. Số va chạm ở cả hai cấu hình là 0/5. Kết quả cho thấy blend làm mượt chuyển điều khiển trong mô phỏng, chưa chứng minh giảm rủi ro trên xe thật.

## 5. Giới hạn

Nêu 4 phần mô phỏng, mỗi phần một hệ quả cụ thể cho kết luận ở trên.

1. Hệ 2 (ToyVLM tiêm lỗi): các lỗi `unsure`, `confident`, `contract` được sinh có chủ đích với ToyVLM đồ chơi; AUROC và hiệu quả guard không chứng minh một VLM thị giác-ngôn ngữ thật phân biệt độ bất định giống vậy.
2. Người lái (expert script): người lái mô phỏng ACC và đổi làn theo nhận thức, không có trễ phản xạ hay sai sót; số takeover/lần và thời gian người lái điều khiển vì vậy có thể khác dữ liệu lái thật.
3. Cảm biến và giao thông kịch bản: danh sách xe có nhiễu/dropout 3 % và các xe khác không phản ứng với ego; kết quả lane/TTC/độ trầy sau hand-back có thể không tổng quát sang camera/LiDAR thật hay giao thông tương tác.
4. Độ trễ đặt sẵn: 0,25–2 s là tham số mô phỏng, không đo trên phần cứng; ngưỡng cổng tuổi và chi phí takeover không thể chuyển trực tiếp thành latency hoặc thời gian phản ứng thực tế.

## Ghi nhận hỗ trợ

Đã dùng Copilot SDK trong VS Code để hỗ trợ tổng hợp số liệu, điền báo cáo và chạy bộ kiểm. Tôi đã đối chiếu lại các số từ `results.json`, CSV và kết quả `verify.py --rerun`; nguồn đọc dự án là README/RUBRIC/RULES của nhánh AV trong repo.
