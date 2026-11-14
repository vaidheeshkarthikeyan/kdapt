# Hospitality demo: Cascade Hotels & Resorts (Opera + Simphony + SAP B1)

Synthetic demo data for the "Hospitality (Opera + Simphony + SAP B1)" ModelSet. All companies, people and
products are fictional, and all money is USD.

| Piece | Where |
|---|---|
| Schemas | `opera, simphony, sapb1_hotel` in `kdapt_demo` (`demo-db` container) |
| Static reference data | `catalog.py` |
| Generator | `generate.py`: seeded, `--as-of` = demo date, checks its storylines after loading |
| Knowledge and demo script | `knowledge.py`: instructions, verified SQL, the 10 demo questions |

Three systems: Opera-style PMS (`opera`), Simphony-style POS (`simphony`) and SAP B1 back office (`sapb1_hotel`). Cross-system foreign keys link storerooms to outlets, recipes to menu items, room-charged checks to reservations, and outlets to hotels. The KPI view `sapb1_hotel.v_outlet_food_cost_monthly` combines B1 purchases with Simphony revenue.

The storylines are listed in the `generate.py` docstring. The demo script and
what each answer shows are in [../DEMO_PLAYBOOK.md](../DEMO_PLAYBOOK.md).

## Rebuild

From `DBaccess/`, with the Docker stack running:

```powershell
python build_demo.py --verticals hotel --as-of 2026-11-20 --reset
```

If a storyline doesn't land, the generator stops and nothing is committed.
After table changes, add `--recreate-modelset`.
