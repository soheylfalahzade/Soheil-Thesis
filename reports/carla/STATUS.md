# وضعیت فاز ۲ - CARLA، Town05_Opt، تقاطع index 14 (2026-11-05)
- فایل‌ها: carla_runner.py (--trace برای ردیابی)، summarize_carla.py، results_carla_v1.jsonl (40 اجرا، 10 seed x 4 سیاست)، rep012.jsonl (تکرار 12 اجرا)
- اجرا: اول CARLA را روشن کن (Start-Process E:\CarlaUE4\CarlaUE4.exe -ArgumentList "-windowed","-ResX=1280","-ResY=720","-quality-level=Low")، 30 ثانیه صبر، سپس carla_venv\Scripts\python.exe carla_runner.py ...
- تأییدشده: چراغ ها با خط ایست spec جور شدند (اختلاف 0 متر)؛ ترافیک عادی در تکرار عمدتاً یکسان
- مشکل باز: آمبولانس در بعضی اجراها عبور نمی کند (حدود 80-109 ثانیه توقف). در تکرار، این شکست تصادفی بود و حتی fixed را هم گرفت (fixed seed=1)؛ علت نامعلوم
- نباید نتیجه گرفت: amb_time_to_cross_s فقط روی اجراهای عبورکرده است (تورش بقا)؛ مقایسه آمبولانس تا رفع مشکل معتبر نیست
- گام بعد: تشخیص علت گیرکردن آمبولانس (اجرای مکرر با --trace تا یک شکست بگیریم)، بعد دوباره 10 seed

## 2026-11-06: نتیجه‌ی بدون نویز (results_carla_v3.jsonl، 40 ردیف، پردازش جدا برای هر اجرا)
- اجرای چند سیاست در یک پردازش ناپایدار بود (8 شکست از 52)؛ در پردازش جدا شکستی دیده نشد. همیشه هر اجرا را جدا کن.
- آمبولانس: fuzzy و preempt ساده هر دو در کف (حدود 2 ثانیه)؛ حدود 5 ثانیه بهتر از fixed/maxpressure؛ بین خودشان فرقی نیست
- توان عبوری: fuzzy از fixed قابل تشخیص نیست؛ maxpressure کمتر. کاهش توقف ترافیک عادی هنوز ادعا نمی شود (تعداد خودروهای رسیده بین سیاست ها فرق دارد)
- هنوز انجام نشده: خطای ادراک (results_noise_mild/severe)، تأیید چشمی چراغ ها، چند تقاطع

## 2026-11-06 (ادامه): نویز و بن‌بست — همه CARLA، Town05_Opt، تقاطع index 14، هر اجرا در پردازش جدا
- نویز ملایم (p_miss 0.1، emerg_as_car 0.1، fp 0.5/min): fuzzy و preempt ساده برای آمبولانس یکی؛ false_preempt_s برای fuzzy کمتر نیست
- نویز شدید بدون all-red: شکست آمبولانس fuzzy 1/10، preempt 4/10 (فیشر p=0.30). ردیابی: بن‌بست تقاطع (9-11 خودرو بی‌حرکت داخل جعبه) نه سیگنال
- نویز شدید با --all-red 2: 20 از 20 عبور؛ بن‌بست محتمل علت (نه اثبات؛ شرایط عوض شده). fuzzy vs preempt: آمبولانس تفاوت قابل تشخیص ندارد؛ false_preempt_s کمتر نیست؛ ترافیک عادی بهتر (توقف -2.24 ثانیه/خودرو) با توان عبوری برابر
- نویز ساختگی است (پارامترهای جاروب، نه خطای اندازه گیری شده آشکارساز)
- باز: تأیید چشمی چراغ ها؛ 4 سیاست بدون نویز با all-red؛ چند تقاطع؛ ادعای مقاوم بودن نسبت به مثبت کاذب هنوز پشتوانه ندارد

## 2026-11-07: رژیم بدون اشباع (inflow 0.25، n_traffic 20، all-red 2، بدون نویز، results_lowflow.jsonl)
- آمبولانس: fuzzy و preempt ساده یکسان (توقف حدود 2 ثانیه)، ~5 ثانیه بهتر از fixed؛ بدون شکست؛ box_jam_s تقریباً 0
- فرضیه اشباع: با inflow 0.5 بن‌بست تقاطع دیده شد (2/40 شکست حتی با all-red)؛ با inflow 0.25 صفر شکست (نشانه، نه اثبات)
- ترافیک عادی: fuzzy توقف متوسط کمتر از fixed/preempt، ولی max_wait مثل fixed؛ maxpressure در ترافیک عادی بهتر
- توان عبوری fuzzy و maxpressure حدود 10% کمتر از fixed؛ علت نامعلوم
- باز: نویز در این رژیم (results_lowflow_noise_*.jsonl)، تأیید چشمی چراغ ها، چند تقاطع

## 2026-11-07: نتیجه‌ی نهایی رژیم بدون اشباع (inflow 0.25، n_traffic 20، all-red 2؛ 40 ردیف؛ نویز در results_lowflow_noise_*.jsonl، هر کدام 20 ردیف)
- بدون نویز، آمبولانس (توقف): fuzzy 2.2 ثانیه، preempt ساده 2.0، maxpressure 5.8، fixed 7.3؛ 0 شکست؛ fuzzy و preempt ساده تفاوت قابل تشخیص ندارند؛ هر دو بهتر از fixed و maxpressure
- بدون نویز، ترافیک عادی: توقف به‌ازای هر خودرو fuzzy 4.4، preempt 7.2، fixed 7.7، maxpressure 2.7؛ max_wait: fuzzy 31.6 (fixed 33.3، preempt 32.0)، maxpressure 13.5؛ توان عبوری fuzzy و maxpressure حدود 0.6-0.7 خودرو در دقیقه کمتر از fixed/preempt (بازه‌ها نزدیک صفر)
- با نویز (mild و severe، 10 seed): 0 شکست آمبولانس؛ fuzzy و preempt ساده تفاوت قابل تشخیص ندارند؛ false_preempt_s برای fuzzy کمتر نیست (mild: -1.1 با بازه [-4.7,+2.6]؛ severe: +3.5 با بازه [-0.1,+7.2]); توقف عادی fuzzy کمتر از preempt (-2.84 و -1.16)
- جمع‌بندی: مزیت fuzzy بر preempt ساده برای آمبولانس در این سناریو نشان داده نشد؛ در ترافیک عادی fuzzy بهتر از fixed/preempt ولی بدتر از maxpressure؛ بن‌بست تقاطع با inflow 0.5 دیده شد و با 0.25 نه (نشانه، نه اثبات)
- محدودیت‌ها: یک تقاطع، یک نقشه، 10 seed، نویز ساختگی (پارامترهای جاروب)، هر اجرا در پردازش جدا؛ نگاشت چراغ‌ها هنوز با چشم تأیید نشده
## 2026-11-09: سویپ با نرخ‌های اندازه‌گیری‌شده (CARLA، ft: 10 seed، p1: 5 seed؛ results_v10_*.jsonl، table_v10.csv)
- p1 = مدل اصلی فاز 1 (روی CARLA عملاً کور)، ft = مدل fine-tune شده روی CARLA؛ ft خوش‌بینانه است (یک مدل سه‌بعدی برای هر کلاس اضطراری، همان تقاطع)
- ft: آمبولانس fuzzy ≈ preempt (توقف 3-4 ثانیه)؛ false_preempt_s هر دو بزرگ (22-73 ثانیه) و fuzzy کمترش نمی‌کند؛ ترافیک عادی ناهمگون؛ تعویض fuzzy بیشتر
- p1: fuzzy بدتر از preempt (آمبولانس 12-35 در برابر 9-15 ثانیه؛ max_wait بیشتر)؛ visibility ثابت 1.0 بود، fallback فعال نشد؛ n=5، بازه‌ها پهن
- فرض مدل نویز: اطمینان/عمر هشدار کاذب U(0.5,0.9) و U(1,5) ثانیه اندازه‌گیری نشده است
- باز: نتیجه‌ی results_v10b (p1 با --use-visibility)، تأیید چشمی چراغ‌ها، چند تقاطع، شکل‌ها
## 2026-11-10
Found: PerceptionNoise drew RNG values in the order of world.get_actors(), which is not stable across runs, so noisy runs (fuzzy and preempt) were not reproducible (e.g. stored p1 ClearNoon fuzzy seed 0: 49 s vs 2 s on rerun). Fix: carla_adapter.read_obs sorts vehicles by (lane, dist_m rounded to 0.01, cls) before noise.step (backup carla_adapter.py.bak_prefix).
All noisy sweeps re-run into v11\ (ft, p1, v10b, swept mild/severe). Pre-fix noisy results are kept under prefix_unsorted_noise_results and are NOT reproducible; do not cite them. See v11\gate_check.txt, v11\audit_report.txt, v11\table_v11.txt.
Figures regenerated from v11 data into figs_carla_v11 (x labels carry per-group seed count n, watermark no longer claims 10 seeds, title explains ft vs p1). Not yet visually checked.
Figures 1,2,4 visually checked OK. Fig 3 (detection) patched: n labels, y ticks, title states carla_ft is DEV/optimistic and parked props are FP without GT.
Fig 3 (detection) patched and regenerated (n labels, y ticks, DEV note, parked-prop FP note). Figs 1,2,4 visually checked OK.

## 2026-11-10 (v12)
Hybrid perception added: API queue/dist/speed + detector emergency class on a camera frame (WSL server, CPU). Oracle: association, distance, speed. Protocol in v12\PROTOCOL.txt (written before results). Results v12\results_hyb_*.jsonl, analysis v12\analysis_v12.txt, gates v12\gate_check.txt.

## 2026-11-10 (v12 results)
Gates passed (3 identical repeats per policy; camera does not perturb traffic). 120/120 rows.
ft in loop: ambulance recognised in ~all visible frames (DEV, optimistic, same junction/camera). p1 in loop: ambulance never recognised in 28/30 runs of ClearNoon/Fog/HardRain; ClearNight found 0.18.
Closed loop ft, fuzzy-preempt: ambulance stop +0.5..+0.6 s (CI lower bound 0.0, no advantage); ordinary vehicles -2.0..-2.5 s/veh (CI excludes 0 in all 4 weathers, but weathers share the same scenes); false_preempt ~0 for both (floor effect, comparison uninformative).
Injected-noise v11 false-preempt (25-75 s) is far above the in-loop detector (~0.1-5 s): treat v11 as pessimistic stress test, not prediction. Cause untested (hypothesis: assumed persistence 1-5 s of injected false alarms).
Oracle: association, distance, speed. Camera sees A0 only. No vision-only mode. See v12\analysis_v12.txt, v12\abs_means.txt, figs_carla_hybrid.

## 2026-11-10 (final)
Held-out capture (seeds 20-22, camera 13 m / -22 / FOV 80) evaluated for carla_ft and yolov8n_fold0; junction phase snapshots; README built from result files; repo synced and committed (not pushed). Visual check of light-to-approach mapping: pending review of figs_sim\fig_sim_junction_phases.png.
