# Logs of the M2 regression runs, 2027-01-01

Raw output behind AC15 of M4 (**not met**), kept for the follow-up issue XIA-163 in M5. The explanation is in section 8 of [GATE_4_EVIDENCE.md](../GATE_4_EVIDENCE.md).

| File | Command | Result |
|---|---|---|
| `full-0-passed-before-m4.txt` | `make m2-test`, 14:35, before M4 | Passed |
| `full-1-failed.txt` | `make m2-test` | Failed: ClickHouse answered `503` |
| `full-2-failed.txt` | `make m2-test` | Failed: code 394. Two more tests stopped because `docker system df` and `du` failed |
| `full-3-failed.txt` | `make m2-test`, no other container running | Failed: code 394 |
| `ac11-alone-1-passed.txt` to `-6-` | only `test_ac11_sigterm_during_an_outage` | Passed, 6 of 6 |
| `load-alone-passed.txt` | `make m2-test-load` | Passed |

Two things were replaced in the copies: the path of this repository by `<repo>`, and the name of another project by `<other-project>`. Nothing else was changed.
