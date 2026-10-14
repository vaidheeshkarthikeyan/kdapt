import React, { useEffect, useState } from 'react';
import { Modal, Form, Switch, Select, Input, Row, Col, Typography } from 'antd';
import { gql, useMutation, useQuery } from '@apollo/client';

const { Text } = Typography;

const THREAD_SETTINGS_QUERY = gql`
  query ThreadSettings($threadId: Int!) {
    threadSettings(threadId: $threadId) {
      id
      threadId
      type
      pinned
      archived
      tags
      cacheEnabled
      scheduleFrequency
      scheduleTimezone
      scheduleCron
      nextScheduledAt
    }
  }
`;

const SET_THREAD_SETTINGS_MUTATION = gql`
  mutation SetThreadSettings(
    $threadId: Int!
    $data: UpdateThreadSettingsInput!
  ) {
    setThreadSettings(threadId: $threadId, data: $data) {
      id
      threadId
      type
      pinned
      archived
      tags
      cacheEnabled
      scheduleFrequency
      scheduleTimezone
      scheduleCron
      nextScheduledAt
    }
  }
`;

export type ThreadSettingsModalProps = {
  open: boolean;
  threadId: number;
  onClose: () => void;
  onSaved?: () => void;
};

const freqOptions = [
  { label: 'Never', value: 'NEVER' },
  { label: 'Daily', value: 'DAILY' },
  { label: 'Weekly', value: 'WEEKLY' },
  { label: 'Custom (cron)', value: 'CUSTOM' },
];

const weekDayOptions = [
  { label: 'Sun', value: 'SUN' },
  { label: 'Mon', value: 'MON' },
  { label: 'Tue', value: 'TUE' },
  { label: 'Wed', value: 'WED' },
  { label: 'Thu', value: 'THU' },
  { label: 'Fri', value: 'FRI' },
  { label: 'Sat', value: 'SAT' },
];

const hours = Array.from({ length: 24 }, (_, i) => ({
  label: `${i}`.padStart(2, '0'),
  value: i,
}));
const minutes = Array.from({ length: 60 }, (_, i) => ({
  label: `${i}`.padStart(2, '0'),
  value: i,
}));

export default function ThreadSettingsModal(props: ThreadSettingsModalProps) {
  const { open, threadId, onClose, onSaved } = props;
  const [form] = Form.useForm<any>();
  const [freq, setFreq] = useState<string>('NEVER');

  const { data, refetch } = useQuery(THREAD_SETTINGS_QUERY, {
    variables: { threadId },
    skip: !open || !threadId,
    fetchPolicy: 'cache-and-network',
  });

  const [setThreadSettings, { loading: saving }] = useMutation(
    SET_THREAD_SETTINGS_MUTATION,
    {
      onCompleted: () => {
        onSaved?.();
        refetch();
        onClose();
      },
      onError: (e) => console.error(e),
    },
  );

  useEffect(() => {
    if (!open) return;
    const s = data?.threadSettings;
    const nextFreq = s?.scheduleFrequency ?? 'NEVER';
    setFreq(nextFreq);
    form.setFieldsValue({
      pinned: s?.pinned ?? false,
      archived: s?.archived ?? false,
      tags: Array.isArray(s?.tags) ? (s?.tags as string[]).join(', ') : '',
      cacheEnabled: s?.cacheEnabled ?? false,
      scheduleFrequency: nextFreq,
      scheduleTimezone: s?.scheduleTimezone ?? 'UTC',
      scheduleCron: s?.scheduleCron ?? '',
      hour: undefined,
      minute: undefined,
      day: undefined,
    });
  }, [open, data]);

  const settings = data?.threadSettings;

  const onSubmit = async () => {
    const values = await form.validateFields();
    const {
      pinned,
      archived,
      tags,
      cacheEnabled,
      scheduleFrequency,
      scheduleTimezone,
      scheduleCron,
      hour,
      minute,
      day,
    } = values;

    let schedule: any = undefined;
    if (scheduleFrequency && scheduleFrequency !== 'NEVER') {
      schedule = { frequency: scheduleFrequency } as any;
      if (scheduleFrequency === 'DAILY') {
        schedule.hour = hour ?? 0;
        schedule.minute = minute ?? 0;
      } else if (scheduleFrequency === 'WEEKLY') {
        schedule.day = day ?? 'MON';
        schedule.hour = hour ?? 0;
        schedule.minute = minute ?? 0;
      } else if (scheduleFrequency === 'CUSTOM') {
        schedule.cron = scheduleCron || '* * * * *';
      }
      if (scheduleFrequency !== 'NEVER') {
        schedule.timezone = scheduleTimezone || 'UTC';
      }
    }

    const payload: any = {
      pinned: Boolean(pinned),
      archived: Boolean(archived),
      tags:
        typeof tags === 'string'
          ? tags
              .split(',')
              .map((t: string) => t.trim())
              .filter(Boolean)
          : tags,
      cacheEnabled,
      schedule,
    };

    await setThreadSettings({ variables: { threadId, data: payload } });
  };

  return (
    <Modal
      title="Thread settings"
      open={open}
      onCancel={onClose}
      onOk={onSubmit}
      okButtonProps={{ loading: saving }}
      destroyOnClose
      confirmLoading={saving}
    >
      <Form
        form={form}
        layout="vertical"
        preserve={false}
        onValuesChange={(changed) => {
          if (
            Object.prototype.hasOwnProperty.call(changed, 'scheduleFrequency')
          ) {
            setFreq(changed.scheduleFrequency);
          }
        }}
      >
        <Row gutter={12}>
          <Col span={12}>
            <Form.Item name="pinned" label="Pinned" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item name="archived" label="Archived" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Col>
        </Row>

        <Form.Item name="tags" label="Tags (comma-separated)">
          <Input placeholder="e.g. sales, q3, important" />
        </Form.Item>
        <Form.Item
          name="cacheEnabled"
          label="Enable cache"
          valuePropName="checked"
        >
          <Switch />
        </Form.Item>

        <Form.Item name="scheduleFrequency" label="Schedule frequency">
          <Select options={freqOptions} />
        </Form.Item>

        {freq && freq !== 'NEVER' && (
          <>
            <Row gutter={12}>
              <Col span={12}>
                <Form.Item name="scheduleTimezone" label="Timezone">
                  <Input placeholder="e.g. UTC" />
                </Form.Item>
              </Col>
              {freq !== 'CUSTOM' && (
                <Col span={12}>
                  <Form.Item name="day" label="Day (Weekly only)">
                    <Select
                      options={weekDayOptions}
                      allowClear
                      placeholder="Only for weekly"
                    />
                  </Form.Item>
                </Col>
              )}
            </Row>

            {freq !== 'CUSTOM' && (
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item name="hour" label="Hour">
                    <Select options={hours} allowClear />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="minute" label="Minute">
                    <Select options={minutes} allowClear />
                  </Form.Item>
                </Col>
              </Row>
            )}

            {freq === 'CUSTOM' && (
              <Form.Item name="scheduleCron" label="Cron expression">
                <Input placeholder="*/5 * * * *" />
              </Form.Item>
            )}
          </>
        )}

        <div style={{ marginTop: 8 }}>
          <Text type="secondary">
            Next scheduled at: {settings?.nextScheduledAt || 'N/A'}
          </Text>
        </div>
      </Form>
    </Modal>
  );
}
