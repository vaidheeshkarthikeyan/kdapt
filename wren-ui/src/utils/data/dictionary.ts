import { ExpressionName } from '@/apollo/client/graphql/__types__';
import { JOIN_TYPE } from '@/utils/enum';

const DefaultText = 'Unknown';

export const getJoinTypeText = (type) =>
  ({
    [JOIN_TYPE.MANY_TO_ONE]: 'Many-to-one',
    [JOIN_TYPE.ONE_TO_MANY]: 'One-to-many',
    [JOIN_TYPE.ONE_TO_ONE]: 'One-to-one',
  })[type] || DefaultText;

export const getExpressionTexts = (type) =>
  ({
    // Aggregations
    [ExpressionName.AVG]: {
      name: 'Average',
      syntax: 'avg(column)',
      description: 'Returns the average of the values in the column.',
    },
    [ExpressionName.COUNT]: {
      name: 'Count',
      syntax: 'count(column)',
      description:
        'Returns the count of non-null rows (also known as records) in the selected data.',
    },
    [ExpressionName.MAX]: {
      name: 'Max',
      syntax: 'max(column)',
      description: 'Returns the largest value found in the column.',
    },
    [ExpressionName.MIN]: {
      name: 'Min',
      syntax: 'min(column)',
      description: 'Returns the smallest value found in the column.',
    },
    [ExpressionName.SUM]: {
      name: 'Sum',
      syntax: 'sum(column)',
      description: 'Adds up all the values of the column.',
    },

    // Math functions
    [ExpressionName.ABS]: {
      name: 'Absolute',
      syntax: 'abs(column)',
      description:
        'Returns the absolute (positive) value of the specified column.',
    },
    [ExpressionName.CBRT]: {
      name: 'Cube root',
      syntax: 'cbrt(column)',
      description: 'Returns the cube root of the number.',
    },
    [ExpressionName.CEIL]: {
      name: 'Ceil',
      syntax: 'ceil(column)',
      description: 'Rounds a decimal up (ceil as in ceiling).',
    },
    [ExpressionName.EXP]: {
      name: 'Exponential',
      syntax: 'exp(column)',
      description:
        'Returns Euler’s number, e, raised to the power of the supplied number.',
    },
    [ExpressionName.FLOOR]: {
      name: 'Floor',
      syntax: 'floor(column)',
      description: 'Rounds a decimal number down.',
    },
    [ExpressionName.LN]: {
      name: 'Natural logarithm',
      syntax: 'ln(column)',
      description: 'Returns the natural logarithm of the number.',
    },
    [ExpressionName.LOG10]: {
      name: 'Log10',
      syntax: 'log10(column)',
      description: 'Returns the base 10 log of the number.',
    },
    [ExpressionName.ROUND]: {
      name: 'Round',
      syntax: 'round(column)',
      description:
        'Rounds a decimal number either up or down to the nearest integer value.',
    },
    [ExpressionName.SIGN]: {
      name: 'Signum',
      syntax: 'sign(column)',
      description: 'Returns the signum function of the number.',
    },

    // Aggregations (extras)
    [ExpressionName.COUNT_DISTINCT]: {
      name: 'Count distinct',
      syntax: 'count(distinct column)',
      description: 'Counts the number of unique non-null values in the column.',
    },
    [ExpressionName.STDDEV]: {
      name: 'Standard deviation',
      syntax: 'stddev(column)',
      description:
        'Returns the sample standard deviation of values in the column.',
    },
    [ExpressionName.VARIANCE]: {
      name: 'Variance',
      syntax: 'variance(column)',
      description: 'Returns the sample variance of values in the column.',
    },
    [ExpressionName.STRING_AGG]: {
      name: 'String aggregate',
      syntax: "string_agg(column, ',')",
      description:
        'Concatenates all non-null values in the column, separated by a comma.',
    },

    // Math (extras)
    [ExpressionName.SQRT]: {
      name: 'Square root',
      syntax: 'sqrt(column)',
      description: 'Returns the square root of the number.',
    },

    // String functions
    [ExpressionName.LENGTH]: {
      name: 'Length',
      syntax: 'length(column)',
      description: 'Returns the number of characters in string.',
    },
    [ExpressionName.LOWER]: {
      name: 'Lowercase',
      syntax: 'lower(column)',
      description: 'Converts the string to lowercase.',
    },
    [ExpressionName.UPPER]: {
      name: 'Uppercase',
      syntax: 'upper(column)',
      description: 'Converts the string to uppercase.',
    },
    [ExpressionName.TRIM]: {
      name: 'Trim',
      syntax: 'trim(column)',
      description: 'Removes leading and trailing whitespace from the string.',
    },
    [ExpressionName.LTRIM]: {
      name: 'Trim left',
      syntax: 'ltrim(column)',
      description: 'Removes leading whitespace from the string.',
    },
    [ExpressionName.RTRIM]: {
      name: 'Trim right',
      syntax: 'rtrim(column)',
      description: 'Removes trailing whitespace from the string.',
    },
    [ExpressionName.INITCAP]: {
      name: 'Title case',
      syntax: 'initcap(column)',
      description:
        'Converts the first letter of each word to uppercase, others to lowercase.',
    },
    [ExpressionName.REVERSE]: {
      name: 'Reverse',
      syntax: 'reverse(column)',
      description: 'Returns string with the characters in reverse order.',
    },
    [ExpressionName.MD5]: {
      name: 'MD5 hash',
      syntax: 'md5(column)',
      description:
        'Returns the MD5 hash of the string as a hexadecimal text value.',
    },

    // Date / Time
    [ExpressionName.EXTRACT_YEAR]: {
      name: 'Year',
      syntax: 'extract(year from column)',
      description: 'Returns the year part of a date or timestamp.',
    },
    [ExpressionName.EXTRACT_MONTH]: {
      name: 'Month',
      syntax: 'extract(month from column)',
      description: 'Returns the month (1-12) of a date or timestamp.',
    },
    [ExpressionName.EXTRACT_DAY]: {
      name: 'Day of month',
      syntax: 'extract(day from column)',
      description:
        'Returns the day of the month (1-31) of a date or timestamp.',
    },
    [ExpressionName.EXTRACT_QUARTER]: {
      name: 'Quarter',
      syntax: 'extract(quarter from column)',
      description: 'Returns the quarter (1-4) of a date or timestamp.',
    },
    [ExpressionName.EXTRACT_WEEK]: {
      name: 'Week of year',
      syntax: 'extract(week from column)',
      description: 'Returns the ISO week number (1-53) of a date or timestamp.',
    },
    [ExpressionName.EXTRACT_DOW]: {
      name: 'Day of week',
      syntax: 'extract(dow from column)',
      description: 'Returns the day of the week (0=Sunday … 6=Saturday).',
    },
    [ExpressionName.EXTRACT_HOUR]: {
      name: 'Hour',
      syntax: 'extract(hour from column)',
      description: 'Returns the hour (0-23) of a timestamp.',
    },
    [ExpressionName.DATE_TRUNC_DAY]: {
      name: 'Truncate to day',
      syntax: "date_trunc('day', column)",
      description: 'Truncates a timestamp to the start of its day.',
    },
    [ExpressionName.DATE_TRUNC_MONTH]: {
      name: 'Truncate to month',
      syntax: "date_trunc('month', column)",
      description:
        'Truncates a date or timestamp to the first day of its month.',
    },
    [ExpressionName.DATE_TRUNC_QUARTER]: {
      name: 'Truncate to quarter',
      syntax: "date_trunc('quarter', column)",
      description:
        'Truncates a date or timestamp to the first day of its quarter.',
    },
    [ExpressionName.DATE_TRUNC_YEAR]: {
      name: 'Truncate to year',
      syntax: "date_trunc('year', column)",
      description: 'Truncates a date or timestamp to January 1 of its year.',
    },

    // Boolean / null
    [ExpressionName.IS_NULL]: {
      name: 'Is null',
      syntax: '(column IS NULL)',
      description:
        'Returns true when the column value is NULL, otherwise false.',
    },
    [ExpressionName.IS_NOT_NULL]: {
      name: 'Is not null',
      syntax: '(column IS NOT NULL)',
      description:
        'Returns true when the column value is not NULL, otherwise false.',
    },

    // Casts
    [ExpressionName.CAST_TEXT]: {
      name: 'Cast to text',
      syntax: 'cast(column AS VARCHAR)',
      description: 'Converts the column value to a string representation.',
    },
    [ExpressionName.CAST_INT]: {
      name: 'Cast to integer',
      syntax: 'cast(column AS INTEGER)',
      description:
        'Converts the column value to an integer (truncates decimals).',
    },
    [ExpressionName.CAST_NUMERIC]: {
      name: 'Cast to numeric',
      syntax: 'cast(column AS DECIMAL(18,2))',
      description:
        'Converts the column value to a decimal number with 2 fractional digits.',
    },
    [ExpressionName.CAST_DATE]: {
      name: 'Cast to date',
      syntax: 'cast(column AS DATE)',
      description: 'Converts the column value to a date (drops time part).',
    },
    [ExpressionName.CAST_TIMESTAMP]: {
      name: 'Cast to timestamp',
      syntax: 'cast(column AS TIMESTAMP)',
      description: 'Converts the column value to a timestamp.',
    },
  })[type] || {
    name: DefaultText,
    syntax: DefaultText,
    description: DefaultText,
  };
