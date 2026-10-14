import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Modal,
  Form,
  Input,
  Typography,
  Button,
  Alert,
  Radio,
  Tag,
  message as antMessage,
} from 'antd';
import LinkOutlined from '@ant-design/icons/LinkOutlined';
import ThunderboltOutlined from '@ant-design/icons/ThunderboltOutlined';
import { FORM_MODE } from '@/utils/enum';
import { ERROR_TEXTS } from '@/utils/error';
import { DiagramModel } from '@/utils/data/type';
import { ModalAction } from '@/hooks/useModalAction';
import {
  createLineageSelectorNameValidator,
  createLineageSelectorValidator,
} from '@/utils/validator';
import { ERROR_CODES, parseGraphQLError } from '@/utils/errorHandler';
import { FieldValue } from '@/components/selectors/lineageSelector/FieldSelect';
import useExpressionFieldOptions from '@/hooks/useExpressionFieldOptions';
import LineageSelector, {
  getLineageOptions,
} from '@/components/selectors/lineageSelector';
import DescriptiveSelector from '@/components/selectors/DescriptiveSelector';
import ErrorCollapse from '@/components/ErrorCollapse';
import {
  useValidateCalculatedFieldMutation,
  useGenerateCalculatedFieldExpressionMutation,
} from '@/apollo/client/graphql/calculatedField.generated';
import { CreateCalculatedFieldInput } from '@/apollo/client/graphql/__types__';

type CalcFieldMode = 'function' | 'custom';

export type CalculatedFieldValue = {
  name: string;
  expression?: string;
  lineage?: FieldValue[];
  customExpression?: string;
  columnId?: number;

  payload: {
    models: DiagramModel[];
    sourceModel: DiagramModel;
  };
};

type Props = ModalAction<
  CalculatedFieldValue,
  { id?: number; data: CreateCalculatedFieldInput }
> & {
  loading?: boolean;
};

export default function AddCalculatedFieldModal(props: Props) {
  const {
    visible,
    loading,
    onSubmit,
    onClose,
    defaultValue,
    payload,
    formMode,
  } = props;

  const isEditMode = formMode === FORM_MODE.EDIT;
  const [error, setError] =
    useState<ReturnType<typeof parseGraphQLError>>(null);

  // Determine initial mode: if a customExpression is present, start in custom mode.
  const [mode, setMode] = useState<CalcFieldMode>(
    defaultValue?.customExpression ? 'custom' : 'function',
  );

  const [form] = Form.useForm();
  const expression = Form.useWatch('expression', form);
  const lineage = Form.useWatch('lineage', form);

  const expressionOptions = useExpressionFieldOptions();

  const models = useMemo(() => payload?.models, [payload]);
  const sourceModel = useMemo(() => payload?.sourceModel, [payload]);

  const [validateCalculatedField] = useValidateCalculatedFieldMutation();
  const [generateExpression, { loading: generating }] =
    useGenerateCalculatedFieldExpressionMutation();
  const [aiDescription, setAiDescription] = useState('');
  const [aiReason, setAiReason] = useState<string | null>(null);
  const validateCalculatedFieldName = useCallback(
    async (name: string) =>
      await validateCalculatedField({
        variables: {
          data: {
            name,
            modelId: sourceModel.modelId,
            columnId: defaultValue?.columnId,
          },
        },
      }),
    [sourceModel, defaultValue],
  );

  useEffect(() => {
    if (!visible) return;
    setMode(defaultValue?.customExpression ? 'custom' : 'function');
    form.setFieldsValue(defaultValue || {});
  }, [form, defaultValue, visible]);

  const fetchOptions = useCallback(
    async (value) => {
      const selectedModel = models.find(
        (model) => model.referenceName === value.referenceName,
      );
      // use current model options when initial
      return getLineageOptions({
        model: selectedModel,
        sourceModel,
        expression,
        values: lineage,
      });
    },
    [models, lineage, expression],
  );

  const reset = () => {
    setError(null);
    form.resetFields();
    setMode('function');
    setAiDescription('');
    setAiReason(null);
  };

  const onAiGenerate = async () => {
    setAiReason(null);
    if (!aiDescription.trim()) {
      antMessage.warning('Please describe what you want first.');
      return;
    }
    try {
      const res = await generateExpression({
        variables: {
          data: {
            modelId: sourceModel.modelId,
            description: aiDescription.trim(),
          },
        },
      });
      const out = res.data?.generateCalculatedFieldExpression;
      if (out?.expression) {
        form.setFieldsValue({ customExpression: out.expression });
        antMessage.success('Expression generated. Review and save.');
      } else {
        setAiReason(out?.reason || 'No expression returned.');
      }
    } catch (err: any) {
      antMessage.error(err.message || 'Failed to generate expression.');
    }
  };

  const submit = () => {
    setError(null);
    form
      .validateFields()
      .then(async (values) => {
        const id = defaultValue?.columnId;
        const modelId = !id ? sourceModel.modelId : undefined;

        // Build the GraphQL mutation payload depending on mode.
        const payloadData: any = {
          modelId,
          name: values.name,
        };
        if (mode === 'function') {
          payloadData.expression = values.expression;
          payloadData.lineage = (values.lineage || []).map(
            (field: any) => field.relationId || field.columnId,
          );
        } else {
          payloadData.customExpression = (values.customExpression || '').trim();
        }

        await onSubmit({
          id,
          data: payloadData,
        });
        onClose();
      })
      .catch((err) => {
        const graphQLError = parseGraphQLError(err);
        if (graphQLError.code === ERROR_CODES.INVALID_CALCULATED_FIELD) {
          setError(graphQLError);
        }
        console.error(err);
      });
  };

  const switchMode = (next: CalcFieldMode) => {
    setMode(next);
    setError(null);
    // Clear the fields that don't apply to the new mode so stale validation doesn't fire.
    if (next === 'function') {
      form.setFieldsValue({ customExpression: undefined });
    } else {
      form.setFieldsValue({ expression: undefined, lineage: undefined });
    }
  };

  return (
    <Modal
      title={`${isEditMode ? 'Update' : 'Add'} calculated field`}
      width={750}
      open={visible}
      onCancel={onClose}
      confirmLoading={loading}
      maskClosable={false}
      destroyOnClose
      afterClose={() => reset()}
      footer={
        <div className="d-flex justify-space-between align-center">
          <div className="text-sm ml-2">
            <LinkOutlined className="gray-6 mr-2" />
            <Typography.Link
              type="secondary"
              href="https://www.postgresql.org/docs/current/functions.html"
              target="_blank"
              rel="noopener noreferrer"
            >
              PostgreSQL function reference
            </Typography.Link>
          </div>
          <div>
            <Button onClick={onClose}>Cancel</Button>
            <Button type="primary" onClick={submit} loading={loading}>
              Save
            </Button>
          </div>
        </div>
      }
    >
      <Form form={form} preserve={false} layout="vertical">
        <Form.Item
          label="Name"
          name="name"
          required
          rules={[
            {
              validator: createLineageSelectorNameValidator(
                validateCalculatedFieldName,
              ),
            },
          ]}
        >
          <Input />
        </Form.Item>

        <Form.Item label="Mode">
          <Radio.Group
            value={mode}
            onChange={(e) => switchMode(e.target.value)}
            optionType="button"
            buttonStyle="solid"
          >
            <Radio.Button value="function">Function</Radio.Button>
            <Radio.Button value="custom">Custom expression</Radio.Button>
          </Radio.Group>
          <div className="text-sm gray-7 mt-1">
            {mode === 'function' ? (
              <span>
                Pick a built-in function and a column or relationship path.
              </span>
            ) : (
              <span>
                Write any PostgreSQL expression that returns a single value per
                row. Reference columns by their <Tag>"column_name"</Tag> or{' '}
                <Tag>"model_name"."column_name"</Tag>. The expression is
                validated against the engine before saving.
              </span>
            )}
          </div>
        </Form.Item>

        {mode === 'function' && (
          <>
            <Form.Item
              label="Select an expression"
              name="expression"
              required={mode === 'function'}
              rules={
                mode === 'function'
                  ? [
                      {
                        required: true,
                        message:
                          ERROR_TEXTS.CALCULATED_FIELD.EXPRESSION.REQUIRED,
                      },
                    ]
                  : []
              }
            >
              <DescriptiveSelector
                placeholder="Select an expression"
                options={expressionOptions}
                descriptiveContentRender={(content) => {
                  return (
                    <>
                      <div className="mb-1">{content?.description || '-'}</div>
                      {content?.expression && (
                        <Typography.Text className="mb-1" code>
                          {content.expression}
                        </Typography.Text>
                      )}
                    </>
                  );
                }}
              />
            </Form.Item>
            <div className="py-1" />
            {!!expression && (
              <Form.Item
                name="lineage"
                rules={[
                  {
                    validator: createLineageSelectorValidator(expression),
                  },
                ]}
              >
                <LineageSelector
                  sourceModel={sourceModel}
                  onFetchOptions={fetchOptions}
                />
              </Form.Item>
            )}
          </>
        )}

        {mode === 'custom' && (
          <>
            <div
              style={{
                background: '#f6f8fa',
                border: '1px solid #d9d9d9',
                borderRadius: 6,
                padding: 12,
                marginBottom: 16,
              }}
            >
              <div className="d-flex align-center mb-2">
                <ThunderboltOutlined
                  style={{ color: '#7546f5', marginRight: 8 }}
                />
                <Typography.Text strong>AI assist</Typography.Text>
                <Typography.Text
                  type="secondary"
                  style={{ marginLeft: 8, fontSize: 12 }}
                >
                  Describe what you want — the assistant will write the SQL.
                </Typography.Text>
              </div>
              <div className="d-flex" style={{ gap: 8 }}>
                <Input.TextArea
                  rows={2}
                  placeholder='e.g. "year part of transaction date" or "vendor name uppercased and trimmed"'
                  value={aiDescription}
                  onChange={(e) => setAiDescription(e.target.value)}
                  disabled={generating}
                  style={{ flex: 1 }}
                />
                <Button
                  type="primary"
                  onClick={onAiGenerate}
                  loading={generating}
                  icon={<ThunderboltOutlined />}
                >
                  Generate
                </Button>
              </div>
              {aiReason && (
                <Alert
                  className="mt-2"
                  type="warning"
                  showIcon
                  message={`Could not generate: ${aiReason}`}
                />
              )}
            </div>
            <Form.Item
              label="Custom SQL expression"
              name="customExpression"
              required
              rules={[
                {
                  validator: (_rule, value) => {
                    const v = (value || '').trim();
                    if (!v) {
                      return Promise.reject(
                        new Error('Custom expression is required.'),
                      );
                    }
                    // Block obvious DDL / multi-statement attempts at the UI layer.
                    // The engine still does the authoritative dry-plan validation.
                    if (/;|--/.test(v)) {
                      return Promise.reject(
                        new Error(
                          'Semicolons and SQL comments are not allowed; the expression must be a single SQL value expression.',
                        ),
                      );
                    }
                    if (
                      /\b(insert|update|delete|drop|alter|create|truncate|grant|revoke)\b/i.test(
                        v,
                      )
                    ) {
                      return Promise.reject(
                        new Error(
                          'DDL / DML keywords are not allowed in a calculated field expression.',
                        ),
                      );
                    }
                    return Promise.resolve();
                  },
                },
              ]}
              extra={
                <span className="gray-7 text-sm">
                  Examples:&nbsp;
                  <Typography.Text code>
                    upper(trim("vendorname"))
                  </Typography.Text>
                  &nbsp;·&nbsp;
                  <Typography.Text code>
                    case when "amount" {'>'} 1000 then 'high' else 'low' end
                  </Typography.Text>
                  &nbsp;·&nbsp;
                  <Typography.Text code>
                    regexp_replace("description", '\s+', ' ', 'g')
                  </Typography.Text>
                </span>
              }
            >
              <Input.TextArea
                rows={6}
                spellCheck={false}
                autoComplete="off"
                placeholder='upper(trim("vendor_name"))'
                style={{ fontFamily: 'monospace', fontSize: 13 }}
              />
            </Form.Item>
          </>
        )}
      </Form>

      {!!error && (
        <Alert
          showIcon
          type="error"
          message={error.shortMessage}
          description={<ErrorCollapse message={error.message} />}
        />
      )}
    </Modal>
  );
}
