import { ExpressionName } from '@/apollo/client/graphql/__types__';
import { getExpressionTexts } from '@/utils/data';
import {
  aggregations,
  booleanFunctions,
  castFunctions,
  dateFunctions,
  mathFunctions,
  stringFunctions,
} from '@/utils/expressionType';
import { useMemo } from 'react';

export default function useExpressionFieldOptions() {
  const expressionOptions = useMemo(() => {
    const convertor = (name: ExpressionName) => {
      const texts = getExpressionTexts(name);
      return {
        label: texts.name,
        value: name,
        content: {
          title: texts.syntax,
          description: texts.description,
          expression: texts.syntax,
        },
      };
    };

    return [
      {
        label: 'Aggregation',
        options: aggregations.map(convertor),
      },
      {
        label: 'Math functions',
        options: mathFunctions.map(convertor),
      },
      {
        label: 'String functions',
        options: stringFunctions.map(convertor),
      },
      {
        label: 'Date / Time',
        options: dateFunctions.map(convertor),
      },
      {
        label: 'Boolean / null',
        options: booleanFunctions.map(convertor),
      },
      {
        label: 'Type cast',
        options: castFunctions.map(convertor),
      },
    ];
  }, []);

  return expressionOptions;
}
