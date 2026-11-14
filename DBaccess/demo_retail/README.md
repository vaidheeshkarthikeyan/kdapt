# Retail demo: Northloom Apparel (SAP Business One-style)

Synthetic demo data for the "Retail (SAP Business One)" ModelSet. All companies, people and
products are fictional, and all money is USD.

| Piece | Where |
|---|---|
| Schemas | `sapb1_retail` in `kdapt_demo` (`demo-db` container) |
| Static reference data | `catalog.py` |
| Generator | `generate.py`: seeded, `--as-of` = demo date, checks its storylines after loading |
| Knowledge and demo script | `knowledge.py`: instructions, verified SQL, the 10 demo questions |

SAP Business One tables and field names (`oitm`, `owhs`, `oitw`, `ocrd`, `oinv`/`inv1`, `orin`/`rin1`, `opor`/`por1`, `opdn`/`pdn1`, `owtr`/`wtr1`). The user-defined tables @KD_PROMO, @KD_MARKDOWN and @KD_OTB_PLAN become `kd_promo`, `kd_markdown` and `kd_otb_plan`.

The storylines are listed in the `generate.py` docstring. The demo script and
what each answer shows are in [../DEMO_PLAYBOOK.md](../DEMO_PLAYBOOK.md).

## Rebuild

From `DBaccess/`, with the Docker stack running:

```powershell
python build_demo.py --verticals retail --as-of 2026-11-20 --reset
```

If a storyline doesn't land, the generator stops and nothing is committed.
After table changes, add `--recreate-modelset`.
