# Linux lab tools

Two small Python utilities for investigating connectivity changes and checking file recovery. The offline tests use simulated inputs. They do not establish the cause of a physical network slowdown.

## Run the offline checks

Use Python 3 on Linux. The recovery drill also requires the Python cryptography package installed in the active environment.

```sh
python3 -I test_lab.py
python3 -I drill.py
```

The seven unit tests cover gateway selection, missing or ambiguous routes, missing interfaces, gateway results and offline comparison. The drill creates disposable sample data, rejects a truncated encrypted copy and verifies the restored file by SHA-256. It does not retain a recovery key or back up real files.

## Compare two local snapshots

On the same Linux machine, capture readings before and after a controlled transfer. Keep the link and workload consistent during each trial.

```sh
python3 -I labcheck.py --label baseline > before.json
# Run the transfer here.
python3 -I labcheck.py --label recheck > after.json
python3 -I labcheck.py --compare before.json after.json
```

Repeat the entire pair for each network configuration. Compare changes in errors and drops alongside elapsed transfer time. Link speed describes a single hop. A counter reset breaks the comparison. Keep raw JSON local.
