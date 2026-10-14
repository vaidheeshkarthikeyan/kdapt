import { COLUMN_TYPE, NODE_TYPE } from '@/utils/enum';
import { ERROR_TEXTS } from '@/utils/error';
import {
  aggregations,
  booleanFunctions,
  castFunctions,
  dateFunctions,
  mathFunctions,
  stringFunctions,
} from '@/utils/expressionType';
import { ExpressionName } from '@/apollo/client/graphql/__types__';

export const createLineageSelectorNameValidator =
  (validateCalculatedField: any) => async (_rule: any, value: string) => {
    if (!value) {
      return Promise.reject(ERROR_TEXTS.CALCULATED_FIELD.NAME.REQUIRED);
    }

    const result = await validateCalculatedField(value);

    const { valid, message } = result?.data?.validateCalculatedField;

    if (!valid) {
      return Promise.reject(message);
    }

    return Promise.resolve();
  };

const STRING_TYPES: COLUMN_TYPE[] = [
  COLUMN_TYPE.VARCHAR,
  COLUMN_TYPE.CHAR,
  COLUMN_TYPE.BPCHAR,
  COLUMN_TYPE.TEXT,
  COLUMN_TYPE.STRING,
  COLUMN_TYPE.NAME,
];

const NUMERIC_TYPES: COLUMN_TYPE[] = [
  COLUMN_TYPE.TINYINT,
  COLUMN_TYPE.INT2,
  COLUMN_TYPE.SMALLINT,
  COLUMN_TYPE.INT4,
  COLUMN_TYPE.INTEGER,
  COLUMN_TYPE.INT8,
  COLUMN_TYPE.BIGINT,
  COLUMN_TYPE.INT64,
  COLUMN_TYPE.NUMERIC,
  COLUMN_TYPE.DECIMAL,
  COLUMN_TYPE.FLOAT4,
  COLUMN_TYPE.REAL,
  COLUMN_TYPE.FLOAT8,
  COLUMN_TYPE.DOUBLE,
];

const DATE_TYPES: COLUMN_TYPE[] = [
  COLUMN_TYPE.DATE,
  COLUMN_TYPE.TIMESTAMP,
  COLUMN_TYPE.TIMESTAMPTZ,
];

const makeCheckAllowType =
  (functions: ExpressionName[], allowTypes: COLUMN_TYPE[]) =>
  (expression: ExpressionName, value) => {
    const isField = [NODE_TYPE.FIELD, NODE_TYPE.CALCULATED_FIELD].includes(
      value.nodeType,
    );

    // ignore if not a column or expression isn't in this category
    if (!isField || !functions.includes(expression)) {
      return true;
    }

    return allowTypes.includes(value.type.toLocaleUpperCase());
  };

export const checkStringFunctionAllowType = makeCheckAllowType(
  stringFunctions,
  STRING_TYPES,
);

export const checkNumberFunctionAllowType = makeCheckAllowType(
  mathFunctions,
  NUMERIC_TYPES,
);

// Aggregations split by which numeric-typed input they require:
// avg/sum/stddev/variance/sqrt-style → numeric; count/count_distinct/max/min/string_agg accept anything.
const NUMERIC_AGGREGATIONS = [
  ExpressionName.AVG,
  ExpressionName.SUM,
  ExpressionName.STDDEV,
  ExpressionName.VARIANCE,
];
export const checkAggregationAllowType = makeCheckAllowType(
  NUMERIC_AGGREGATIONS,
  NUMERIC_TYPES,
);

export const checkDateFunctionAllowType = makeCheckAllowType(
  dateFunctions,
  DATE_TYPES,
);

// Cast/Boolean accept any column type — no extra check needed.
const _UNCONSTRAINED = [...castFunctions, ...booleanFunctions, ...aggregations];
void _UNCONSTRAINED; // referenced for future per-cast type checks

export const createLineageSelectorValidator =
  (expression: ExpressionName) =>
  (_rule: any, value: Record<string, any>[]) => {
    if (!value)
      return Promise.reject(
        new Error(ERROR_TEXTS.CALCULATED_FIELD.LINEAGE.REQUIRED),
      );

    const lastValue = value[value.length - 1];
    if (
      ![NODE_TYPE.FIELD, NODE_TYPE.CALCULATED_FIELD].includes(
        lastValue.nodeType,
      )
    ) {
      return Promise.reject(
        new Error(ERROR_TEXTS.CALCULATED_FIELD.LINEAGE.REQUIRED),
      );
    }

    if (!checkStringFunctionAllowType(expression, lastValue)) {
      return Promise.reject(
        new Error(ERROR_TEXTS.CALCULATED_FIELD.LINEAGE.INVALID_STRING_TYPE),
      );
    }

    if (!checkNumberFunctionAllowType(expression, lastValue)) {
      return Promise.reject(
        new Error(ERROR_TEXTS.CALCULATED_FIELD.LINEAGE.INVALID_NUMBER_TYPE),
      );
    }

    if (!checkAggregationAllowType(expression, lastValue)) {
      return Promise.reject(
        new Error(ERROR_TEXTS.CALCULATED_FIELD.LINEAGE.INVALID_NUMBER_TYPE),
      );
    }

    if (!checkDateFunctionAllowType(expression, lastValue)) {
      return Promise.reject(
        new Error('This function requires a date or timestamp column.'),
      );
    }

    return Promise.resolve();
  };
