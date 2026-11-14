# Manufacturing demo: Ridgeline Flow Systems (Dynamics AX-style)

Synthetic demo data for the "Manufacturing (Dynamics AX)" ModelSet. All companies, people and
products are fictional, and all money is USD.

| Piece | Where |
|---|---|
| Schemas | `ax_mfg` in `kdapt_demo` (`demo-db` container) |
| Static reference data | `catalog.py` |
| Generator | `generate.py`: seeded, `--as-of` = demo date, checks its storylines after loading |
| Knowledge and demo script | `knowledge.py`: instructions, verified SQL, the 10 demo questions |

Dynamics AX 2012 table and field names in snake_case (`invent_table`, `bom`, `prod_table`, `prod_journal_route`, `wrk_ctr_table`, ...), plus the KPI view `v_work_center_oee_weekly`.

The storylines are listed in the `generate.py` docstring. The demo script and
what each answer shows are in [../DEMO_PLAYBOOK.md](../DEMO_PLAYBOOK.md).

## Rebuild

From `DBaccess/`, with the Docker stack running:

```powershell
python build_demo.py --verticals mfg --as-of 2026-11-20 --reset
```

If a storyline doesn't land, the generator stops and nothing is committed.
After table changes, add `--recreate-modelset`.
