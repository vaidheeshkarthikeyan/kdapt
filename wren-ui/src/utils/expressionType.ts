import { ExpressionName } from '@/apollo/client/graphql/__types__';

export const aggregations = [
  ExpressionName.AVG,
  ExpressionName.COUNT,
  ExpressionName.COUNT_DISTINCT,
  ExpressionName.MAX,
  ExpressionName.MIN,
  ExpressionName.SUM,
  ExpressionName.STDDEV,
  ExpressionName.VARIANCE,
  ExpressionName.STRING_AGG,
];

export const mathFunctions = [
  ExpressionName.ABS,
  ExpressionName.CBRT,
  ExpressionName.CEIL,
  ExpressionName.EXP,
  ExpressionName.FLOOR,
  ExpressionName.LN,
  ExpressionName.LOG10,
  ExpressionName.ROUND,
  ExpressionName.SIGN,
  ExpressionName.SQRT,
];

export const stringFunctions = [
  ExpressionName.LENGTH,
  ExpressionName.LOWER,
  ExpressionName.UPPER,
  ExpressionName.TRIM,
  ExpressionName.LTRIM,
  ExpressionName.RTRIM,
  ExpressionName.INITCAP,
  ExpressionName.REVERSE,
  ExpressionName.MD5,
];

export const dateFunctions = [
  ExpressionName.EXTRACT_YEAR,
  ExpressionName.EXTRACT_MONTH,
  ExpressionName.EXTRACT_DAY,
  ExpressionName.EXTRACT_QUARTER,
  ExpressionName.EXTRACT_WEEK,
  ExpressionName.EXTRACT_DOW,
  ExpressionName.EXTRACT_HOUR,
  ExpressionName.DATE_TRUNC_DAY,
  ExpressionName.DATE_TRUNC_MONTH,
  ExpressionName.DATE_TRUNC_QUARTER,
  ExpressionName.DATE_TRUNC_YEAR,
];

export const booleanFunctions = [
  ExpressionName.IS_NULL,
  ExpressionName.IS_NOT_NULL,
];

export const castFunctions = [
  ExpressionName.CAST_TEXT,
  ExpressionName.CAST_INT,
  ExpressionName.CAST_NUMERIC,
  ExpressionName.CAST_DATE,
  ExpressionName.CAST_TIMESTAMP,
];
