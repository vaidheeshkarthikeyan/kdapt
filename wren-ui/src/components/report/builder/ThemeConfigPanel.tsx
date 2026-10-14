import { Form, Select, Switch, InputNumber, Typography } from 'antd';
import { HexColorPicker } from 'react-colorful';
import { useState, useEffect } from 'react';
import { ReportTheme } from '../types';

interface Props {
  theme: ReportTheme;
  onChange: (theme: ReportTheme) => void;
}

export default function ThemeConfigPanel({ theme, onChange }: Props) {
  const [form] = Form.useForm();

  useEffect(() => {
    form.setFieldsValue(theme);
  }, [theme, form]);

  const onValuesChange = (_: any, allValues: any) => {
    onChange({ ...theme, ...allValues });
  };

  return (
    <div style={{ padding: '0 4px' }}>
      <Typography.Text strong style={{ display: 'block', marginBottom: 12 }}>
        Theme
      </Typography.Text>
      <Form
        form={form}
        layout="vertical"
        size="small"
        onValuesChange={onValuesChange}
      >
        <Form.Item label="Primary color">
          <HexColorPicker
            color={theme.primaryColor}
            onChange={(color) => {
              onChange({ ...theme, primaryColor: color });
            }}
            style={{ width: '100%', height: 120 }}
          />
          <div style={{ marginTop: 4, fontSize: 12, color: 'var(--gray-7)' }}>
            {theme.primaryColor}
          </div>
        </Form.Item>

        <Form.Item label="Header background">
          <HexColorPicker
            color={theme.headerBgColor}
            onChange={(color) => {
              onChange({ ...theme, headerBgColor: color });
            }}
            style={{ width: '100%', height: 120 }}
          />
          <div style={{ marginTop: 4, fontSize: 12, color: 'var(--gray-7)' }}>
            {theme.headerBgColor}
          </div>
        </Form.Item>

        <Form.Item label="Font family" name="fontFamily">
          <Select
            options={[
              { value: 'sans-serif', label: 'Sans-serif (default)' },
              { value: 'serif', label: 'Serif (default)' },
              { value: 'mono', label: 'Monospace' },
              { value: 'inter', label: 'Inter' },
              { value: 'roboto', label: 'Roboto' },
              { value: 'arial', label: 'Arial' },
              { value: 'verdana', label: 'Verdana' },
              { value: 'georgia', label: 'Georgia' },
              { value: 'times', label: 'Times New Roman' },
              { value: 'garamond', label: 'Garamond' },
            ]}
          />
        </Form.Item>

        <Form.Item label="Font size" name="fontSize">
          <Select
            options={[
              { value: 'xs', label: 'Extra small (11px)' },
              { value: 'sm', label: 'Small (13px)' },
              { value: 'md', label: 'Medium (14px)' },
              { value: 'lg', label: 'Large (16px)' },
              { value: 'xl', label: 'Extra large (18px)' },
              { value: 'xxl', label: 'Huge (22px)' },
            ]}
          />
        </Form.Item>

        <Form.Item label="Page size" name="pageSize">
          <Select
            options={[
              { value: 'A4', label: 'A4' },
              { value: 'LETTER', label: 'Letter' },
            ]}
          />
        </Form.Item>

        <Form.Item label="Orientation" name="orientation">
          <Select
            options={[
              { value: 'portrait', label: 'Portrait' },
              { value: 'landscape', label: 'Landscape' },
            ]}
          />
        </Form.Item>

        <Form.Item
          label="Show page numbers"
          name="showPageNumbers"
          valuePropName="checked"
        >
          <Switch />
        </Form.Item>

        <Form.Item
          label="Show generated date"
          name="showGeneratedAt"
          valuePropName="checked"
        >
          <Switch />
        </Form.Item>
      </Form>
    </div>
  );
}
