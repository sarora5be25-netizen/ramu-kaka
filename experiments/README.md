# Real-data checks

| Script | Data | Output |
|---|---|---|
| `cwru_validation.py` | CWRU bearing data (download it, see the main README) | `cwru_results.txt` |
| `cwru_load_check.py` | Same CWRU data: alarm events with the 4-of-6 rule, and shape features for loads the box never learned | `cwru_load_check_results.txt` |
| `kaist_check.py` | `kaist_windows.csv`: 720 one-second windows (current and vibration) cut from the KAIST rotating-machine dataset, CC BY 4.0 | `kaist_check_results.txt` |
| `bench_proof.py` | Our own logged runs from `python -m ramukaka.live --label ...` | prints the results table (no runs logged yet) |

All of these are lab data or tools. None is a test on a workshop machine. See `FIELD_TEST.md`.
