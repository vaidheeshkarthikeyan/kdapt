import { useState, useCallback } from 'react';
import {
  Modal,
  Input,
  Row,
  Col,
  Tabs,
  Button,
  Space,
  Typography,
  message,
} from 'antd';
import { useMutation } from '@apollo/client';
import { nanoid } from 'nanoid';
import { UPDATE_REPORT_TEMPLATE } from '@/apollo/client/graphql/reportTemplate';
import TemplateSectionList from './TemplateSectionList';
import SectionConfigPanel from './SectionConfigPanel';
import ThemeConfigPanel from './ThemeConfigPanel';
import SectionTypeSelector from './SectionTypeSelector';
import TemplatePreviewPane from './TemplatePreviewPane';
import {
  ReportTemplate,
  ReportTemplateConfig,
  ReportSection,
  ReportSectionType,
  ReportData,
} from '../types';

const DEFAULT_SECTION_CONFIGS: Record<ReportSectionType, any> = {
  HEADING: { text: 'New Section', level: 2 },
  AI_ANSWER: { includeRowCount: true },
  DATA_TABLE: { maxRows: 50, showColumnTypes: false, striped: true },
  CHART_ECHARTS: { height: 300 },
  CHART_VISX: { height: 300, defaultStyle: 'BAR' },
  SQL_BLOCK: { formatted: true },
  METRIC_CARD: {
    valueColumn: '',
    rowIndex: 0,
    label: 'Result',
    format: 'number',
  },
  DIVIDER: { style: 'solid' },
  SPACER: { height: 16 },
  CUSTOM_TEXT: { markdown: '' },
};

interface Props {
  open: boolean;
  template: ReportTemplate;
  reportData: ReportData | null;
  onClose: (saved: boolean) => void;
}

export default function TemplateBuilderModal({
  open,
  template,
  reportData,
  onClose,
}: Props) {
  const [name, setName] = useState(template.name);
  const [config, setConfig] = useState<ReportTemplateConfig>(() =>
    JSON.parse(JSON.stringify(template.config)),
  );
  const [selectedSectionId, setSelectedSectionId] = useState<string | null>(
    null,
  );
  const [saving, setSaving] = useState(false);

  const [updateTemplate] = useMutation(UPDATE_REPORT_TEMPLATE);

  const selectedSection =
    config.sections.find((s) => s.id === selectedSectionId) || null;

  const addSection = useCallback(
    (type: ReportSectionType) => {
      const newSection: ReportSection = {
        id: nanoid(8),
        type,
        visible: true,
        order: config.sections.length,
        config: DEFAULT_SECTION_CONFIGS[type] || {},
      };
      setConfig((prev) => ({
        ...prev,
        sections: [...prev.sections, newSection],
      }));
      setSelectedSectionId(newSection.id);
    },
    [config.sections.length],
  );

  const moveSection = useCallback((id: string, direction: 'up' | 'down') => {
    setConfig((prev) => {
      const sorted = [...prev.sections].sort((a, b) => a.order - b.order);
      const idx = sorted.findIndex((s) => s.id === id);
      if (idx < 0) return prev;
      const swapIdx = direction === 'up' ? idx - 1 : idx + 1;
      if (swapIdx < 0 || swapIdx >= sorted.length) return prev;
      const newSorted = [...sorted];
      [newSorted[idx], newSorted[swapIdx]] = [
        newSorted[swapIdx],
        newSorted[idx],
      ];
      const reOrdered = newSorted.map((s, i) => ({ ...s, order: i }));
      return { ...prev, sections: reOrdered };
    });
  }, []);

  const toggleVisible = useCallback((id: string) => {
    setConfig((prev) => ({
      ...prev,
      sections: prev.sections.map((s) =>
        s.id === id ? { ...s, visible: !s.visible } : s,
      ),
    }));
  }, []);

  const deleteSection = useCallback((id: string) => {
    setConfig((prev) => ({
      ...prev,
      sections: prev.sections.filter((s) => s.id !== id),
    }));
    setSelectedSectionId((prev) => (prev === id ? null : prev));
  }, []);

  const updateSectionConfig = useCallback((id: string, sectionConfig: any) => {
    setConfig((prev) => ({
      ...prev,
      sections: prev.sections.map((s) =>
        s.id === id ? { ...s, config: sectionConfig } : s,
      ),
    }));
  }, []);

  const updateTheme = useCallback((theme: ReportTemplateConfig['theme']) => {
    setConfig((prev) => ({ ...prev, theme }));
  }, []);

  const onSave = async () => {
    setSaving(true);
    try {
      await updateTemplate({
        variables: {
          where: { id: template.id },
          data: { name, config },
        },
      });
      message.success('Template saved.');
      onClose(true);
    } catch (err: any) {
      message.error(`Failed to save: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  // Merge config into a draft template for preview
  const draftTemplate: ReportTemplate = { ...template, name, config };

  return (
    <Modal
      open={open}
      title={`Edit Template: ${name}`}
      width="95vw"
      style={{ top: 20 }}
      bodyStyle={{
        height: 'calc(90vh - 110px)',
        overflowY: 'hidden',
        padding: 0,
      }}
      footer={
        <Space>
          <Button onClick={() => onClose(false)}>Cancel</Button>
          <Button type="primary" loading={saving} onClick={onSave}>
            Save template
          </Button>
        </Space>
      }
      onCancel={() => onClose(false)}
    >
      <Row style={{ height: '100%' }}>
        {/* Left: section list + config */}
        <Col
          span={7}
          style={{
            borderRight: '1px solid var(--gray-4)',
            height: '100%',
            overflowY: 'auto',
            padding: '12px 12px 12px 16px',
          }}
        >
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Template name"
            style={{ marginBottom: 12 }}
          />
          <Tabs
            size="small"
            defaultActiveKey="sections"
            items={[
              {
                key: 'sections',
                label: 'Sections',
                children: (
                  <>
                    <SectionTypeSelector onAdd={addSection} />
                    <div style={{ marginTop: 12 }}>
                      <TemplateSectionList
                        sections={config.sections}
                        selectedId={selectedSectionId}
                        onSelect={setSelectedSectionId}
                        onMove={moveSection}
                        onToggleVisible={toggleVisible}
                        onDelete={deleteSection}
                      />
                    </div>
                  </>
                ),
              },
              {
                key: 'config',
                label: 'Config',
                children: (
                  <SectionConfigPanel
                    section={selectedSection}
                    columns={reportData?.columns}
                    onChange={updateSectionConfig}
                  />
                ),
              },
              {
                key: 'theme',
                label: 'Theme',
                children: (
                  <ThemeConfigPanel
                    theme={config.theme}
                    onChange={updateTheme}
                  />
                ),
              },
            ]}
          />
        </Col>
        {/* Right: live preview */}
        <Col
          span={17}
          style={{ height: '100%', overflowY: 'auto', padding: 16 }}
        >
          <TemplatePreviewPane
            template={draftTemplate}
            reportData={reportData}
          />
        </Col>
      </Row>
    </Modal>
  );
}
