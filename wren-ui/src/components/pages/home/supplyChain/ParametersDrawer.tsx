import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Button,
  Drawer,
  InputNumber,
  Space,
  Spin,
  Typography,
  message,
} from 'antd';
import { fetchParameters, PlanningParameter, updateParameters } from './api';

const { Text, Title } = Typography;

// Planning parameters are the business rules the engine applies. Grouped so
// the demo can show "your formulas, your thresholds" in plain language.
const GROUPS: { title: string; names: string[] }[] = [
  {
    title: 'Stock policy',
    names: [
      'service_level',
      'review_period_weeks',
      'order_cover_weeks',
      'planning_horizon_weeks',
    ],
  },
  {
    title: 'Factory recommendation weights',
    names: [
      'weight_price',
      'weight_lead_time',
      'weight_on_time',
      'weight_quality',
      'weight_material',
    ],
  },
  {
    title: 'Red-flag thresholds',
    names: [
      'low_cover_weeks',
      'excess_cover_weeks',
      'late_shipment_days',
      'on_time_tolerance_days',
      'supplier_decline_points',
      'material_price_rise_pct',
    ],
  },
];

const label = (name: string) =>
  name
    .replace(/^weight_/, '')
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());

interface Props {
  open: boolean;
  onClose: () => void;
  onSavedAndReplan: () => Promise<void>;
}

export default function ParametersDrawer({
  open,
  onClose,
  onSavedAndReplan,
}: Props) {
  const [params, setParams] = useState<PlanningParameter[] | null>(null);
  const [draft, setDraft] = useState<Record<string, number>>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setParams(null);
    fetchParameters()
      .then((p) => {
        setParams(p);
        setDraft(
          Object.fromEntries(
            p.map((x) => [x.parameter_name, Number(x.parameter_value)]),
          ),
        );
      })
      .catch((e) => message.error(e.message));
  }, [open]);

  const byName = useMemo(
    () => Object.fromEntries((params || []).map((p) => [p.parameter_name, p])),
    [params],
  );
  const changed = (params || []).filter(
    (p) => Number(p.parameter_value) !== draft[p.parameter_name],
  );

  const save = async () => {
    setSaving(true);
    try {
      await updateParameters(
        Object.fromEntries(
          changed.map((p) => [p.parameter_name, draft[p.parameter_name]]),
        ),
      );
      message.success(`Saved ${changed.length} parameter(s). Re-planning…`);
      onClose();
      await onSavedAndReplan();
    } catch (e: any) {
      message.error(e.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Drawer
      open={open}
      onClose={onClose}
      width={560}
      title="Planning parameters"
      extra={
        <Button
          type="primary"
          disabled={!changed.length}
          loading={saving}
          onClick={save}
        >
          Save &amp; re-plan
        </Button>
      }
    >
      {!params ? (
        <Spin style={{ display: 'block', marginTop: 80 }} />
      ) : (
        <Space direction="vertical" size={24} style={{ width: '100%' }}>
          <Alert
            type="info"
            showIcon
            message="These are the business rules behind every forecast, order and red flag."
            description="Change a value and re-plan to see how stock levels, order recommendations and factory choices respond. Your own formulas and thresholds plug in here."
          />
          {GROUPS.map((g) => (
            <div key={g.title}>
              <Title level={5}>{g.title}</Title>
              {g.names
                .filter((n) => byName[n])
                .map((n) => (
                  <div
                    key={n}
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: 16,
                      marginBottom: 12,
                    }}
                  >
                    <div style={{ flex: 1 }}>
                      <Text strong>{label(n)}</Text>
                      <br />
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        {byName[n].description}
                      </Text>
                    </div>
                    <InputNumber
                      value={draft[n]}
                      step={
                        byName[n].unit === 'ratio' ||
                        byName[n].unit === 'weight'
                          ? 0.01
                          : 1
                      }
                      min={0}
                      max={byName[n].unit === 'ratio' ? 0.999 : undefined}
                      onChange={(v) =>
                        setDraft((d) => ({ ...d, [n]: Number(v ?? 0) }))
                      }
                      addonAfter={byName[n].unit}
                      style={{ width: 170 }}
                    />
                  </div>
                ))}
            </div>
          ))}
        </Space>
      )}
    </Drawer>
  );
}
