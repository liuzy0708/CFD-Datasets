# Compound Fault Diagnosis Dataset of Rotating Machinery

<img width="666" alt="Rotating machinery test rig with a motor, shaft, gearbox, accelerometer and blower" src="https://user-images.githubusercontent.com/115722686/195636988-4477e226-16f5-4215-8601-febda5109235.png" />

## Dataset Summary

This dataset contains **2,828 single-channel vibration signals** collected on a centrifugal multi-stage impeller blower test rig. Each signal contains **4,096 samples**. The experiment pairs four bearing conditions with two gearwheel conditions, yielding eight classes. The paired design lets researchers compare a bearing fault in isolation with the same fault in the presence of a defective gearwheel.

## Data Availability

- [Original CSV files on GitHub](https://github.com/liuzy0708/CFD-Datasets) — one file per condition, F0 through F7.
- [Hugging Face dataset](https://huggingface.co/datasets/Samlzy/THU-Compound-Fault-Diagnosis) — the same eight files plus a labeled Parquet table.

## Supported Tasks and Benchmark Use Cases

- Eight-class fault diagnosis from vibration signals
- Joint prediction of bearing and gearwheel conditions
- Detection of compound faults and comparison with single faults
- Active learning under limited labeling budgets
- Anomaly detection using F0 as the healthy reference

## Dataset Structure

### Fault Types and Class Distribution

| Class | Bearing condition | Gearwheel condition | Signals |
|:------|:------------------|:--------------------|--------:|
| F0 | Normal | Normal | 388 |
| F1 | Normal | Defective | 76 |
| F2 | Inner-ring fault | Normal | 481 |
| F3 | Inner-ring fault | Defective | 89 |
| F4 | Outer-ring fault | Normal | 451 |
| F5 | Outer-ring fault | Defective | 274 |
| F6 | Missing balls | Normal | 544 |
| F7 | Missing balls | Defective | 525 |
| **Total** | | | **2,828** |

F0 is the healthy reference. F3, F5 and F7 represent compound faults. F1, F2, F4 and F6 represent single faults.

### Data Fields

The CSV header is exactly `chid,wave`. The first field is **`chid`** (channel ID). The spelling `chip` in the earlier GitHub README was a documentation error. All 2,828 records have `chid=1`. The class comes from the filename.

| CSV field | Stored representation | How to read it |
|:--|:--|:--|
| `chid` | Integer | Acquisition channel, always 1 in this release |
| `wave` | String | Remove the final semicolon, split on semicolons and parse 4,096 finite numbers in order |

The comma separates the two columns. The final semicolon terminates the last value and adds no sample. Preserve the order of the values within each row.

The Hub table adds `source_file`, `row_index` (zero-based within the source file, excluding the header), `fault_class`, `bearing_condition` and `gear_condition`. It stores `wave` as a list of float64 values. Use the pair `(source_file, row_index)` to locate the corresponding original record.

### Sampling and preprocessing

The [maintainer's clarification in Issue #2](https://github.com/liuzy0708/CFD-Datasets/issues/2#issuecomment-2817085486) reports **8,192 points per minute** for the original acquisition. The CSV files contain the values saved during acquisition. Each row holds **4,096 points**, and the Parquet conversion preserves every point.

If sampling was uniform and continuous, the reported setting corresponds to **8,192 / 60 ≈ 136.53 Hz**, or a nominal 30-second window per row. The files contain no timestamps to verify that timing or establish continuity between rows. Using 8,192 Hz would scale a frequency axis by a factor of 60.

The [preceding question](https://github.com/liuzy0708/CFD-Datasets/issues/2#issuecomment-2817074994) refers to a **1/8 downsampling** step in the papers. The author’s reply confirms the acquisition setting and leaves the preprocessing details unspecified. For example, retaining one eighth of the points along the time axis would yield 512 values per row. The released rows contain all 4,096 values. For replication, check the target paper for the axis, filtering and selection rule before applying any reduction.

## Reading the Original CSV Files

```bash
git clone https://github.com/liuzy0708/CFD-Datasets.git
cd CFD-Datasets
```

Read one signal from the repository root with the Python standard library.

```python
import csv
import math

with open("F0.csv", encoding="utf-8", newline="") as f:
    row = next(csv.DictReader(f))
    raw = row["wave"]
    if not raw.endswith(";"):
        raise ValueError("Missing terminal semicolon")
    wave = list(map(float, raw[:-1].split(";")))
    if len(wave) != 4096 or not all(map(math.isfinite, wave)):
        raise ValueError("Invalid waveform")
    print(int(row["chid"]), len(wave), wave[:3])  # 1 4096 [0.1206, 0.2158, 0.3722]
```

## Integrity Checks

Run the following commands from the repository root with Python 3.9 or later. The scripts read local files by default.

```bash
python scripts/read_cfd.py . --label F3 --index 0
python scripts/verify_cfd.py .
```

The verifier checks the eight headers, per-class counts, channel IDs, delimiters, finite values, lengths and SHA-256 digests of the data and MIT license. Use a clean checkout with original line endings. A Git checkout that rewrites CRLF bytes can change the hashes.

To compare all original files with the published Parquet table in a separate directory, run the commands below. The download uses a pinned Hub revision and leaves existing files intact.

```bash
python -m pip install pyarrow
python scripts/verify_cfd.py ./hub-data --hub --download
python scripts/read_cfd.py ./hub-data --parquet --label F3 --index 0
```

## Quick Start on Hugging Face

Install the [Datasets](https://huggingface.co/docs/datasets/) library with `python -m pip install datasets`. The default configuration reads only `cfd.parquet`.

```python
from datasets import load_dataset

ds = load_dataset("Samlzy/THU-Compound-Fault-Diagnosis", split="train")
print(len(ds), ds[0]["fault_class"], len(ds[0]["wave"]))  # 2828 F0 4096
```

## Evaluation Notes

The single `train` split contains the entire release. F0–F7 identify fault conditions. They do not define evaluation folds. No official test partition or run IDs are supplied. Use `wave` as the only model input for signal classification. Keep the source filename, row index and target labels out of the features.

Report your split method, random seed, class counts and per-class scores. F6 has 544 records and F1 has 76, so macro-F1 or balanced accuracy can help interpret overall accuracy. If you subdivide signals, assign the parent rows to splits first. A random row split cannot establish generalization to unseen runs.

## Experimental Setup

The Guangdong Province Key Laboratory for Petrochemical Equipment Fault Diagnosis used a centrifugal multi-stage impeller blower driven by a three-phase induction motor. The rig includes a shaft, bearings and a gearbox. A CTC accelerometer mounted vertically on the gearbox recorded vibration. The CSV files provide no amplitude unit or timestamps.

![Photograph of the blower test rig](https://user-images.githubusercontent.com/115722686/195637306-ac88470b-9b61-45de-89aa-a94cfed8cfa8.png)

## Citation

Please cite the relevant work on [compound fault diagnosis](https://doi.org/10.1109/TASE.2023.3325271) and [diagnosis with limited expert interaction](https://doi.org/10.1109/TCST.2022.3200214).

```bibtex
@article{Liu2024CompoundFaultDiagnosis,
  title   = {A Discrimination-Guided Active Learning Method Based on Marginal Representations for Industrial Compound Fault Diagnosis},
  author  = {Liu, Zeyi and Zhang, Jingfei and He, Xiao},
  journal = {IEEE Transactions on Automation Science and Engineering},
  volume  = {21},
  number  = {4},
  pages   = {6411--6422},
  year    = {2024},
  doi     = {10.1109/TASE.2023.3325271}
}

@article{Liu2023RotatingMachinery,
  title   = {Fault Diagnosis of Rotating Machinery With Limited Expert Interaction: A Multicriteria Active Learning Approach Based on Broad Learning System},
  author  = {Liu, Zeyi and Zhang, Jingfei and He, Xiao and Zhang, Qinghua and Sun, Guoxi and Zhou, Donghua},
  journal = {IEEE Transactions on Control Systems Technology},
  volume  = {31},
  number  = {2},
  pages   = {953--960},
  year    = {2023},
  doi     = {10.1109/TCST.2022.3200214}
}
```

## License

This release preserves the [MIT License](./LICENSE) from the original GitHub repository. Copyright (c) 2022 liuzy0708.

## Acknowledgements

We acknowledge the support of the Guangdong Province Key Laboratory for Petrochemical Equipment Fault Diagnosis and the contributions of the THUFDD Group led by Prof. Xiao He and Prof. Donghua Zhou.

## Contact and Contributions

Please [open an issue](https://github.com/liuzy0708/CFD-Datasets/issues) for data questions or submit a pull request for documentation corrections. For a record-specific report, include the source filename and zero-based row index.

For any inquiries or questions regarding the dataset, please contact [liuzy21@mails.tsinghua.edu.cn](mailto:liuzy21@mails.tsinghua.edu.cn).
