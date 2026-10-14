import { useState } from 'react';
import { Path, SETUP } from '@/utils/enum';
import { useRouter } from 'next/router';
import {
  useListDataSourceTablesQuery,
  useSaveTablesMutation,
} from '@/apollo/client/graphql/dataSource.generated';

export default function useSetupModels() {
  const [stepKey] = useState(SETUP.SELECT_MODELS);

  const router = useRouter();
  // KDAPT multi-model: when set, this wizard is adding tables to an existing
  // ModelSet. The DataSource is shared and already configured, so we don't
  // reuse the legacy "back goes to /setup/connection" behaviour.
  const modelSetId = router.query.modelSetId as string | undefined;
  const isAddingToExistingModelSet = Boolean(modelSetId);

  const { data, loading: fetching } = useListDataSourceTablesQuery({
    fetchPolicy: 'no-cache',
    onError: (error) => console.error(error),
  });

  // Handle errors via try/catch blocks rather than onError callback
  const [saveTablesMutation, { loading: submitting }] = useSaveTablesMutation();

  const submitModels = async (tables: string[]) => {
    try {
      await saveTablesMutation({
        variables: {
          data: { tables },
        },
      });
      if (isAddingToExistingModelSet) {
        router.push({
          pathname: Path.OnboardingRelationships,
          query: { modelSetId },
        });
      } else {
        router.push(Path.OnboardingRelationships);
      }
    } catch (error) {
      console.error(error);
    }
  };

  const onBack = () => {
    if (isAddingToExistingModelSet) {
      // No connection step to go back to — exit the wizard cleanly.
      router.push(Path.Modeling);
      return;
    }
    router.push(Path.OnboardingConnection);
  };

  const onNext = (data: { selectedTables: string[] }) => {
    submitModels(data.selectedTables);
  };

  return {
    submitting,
    fetching,
    stepKey,
    onBack,
    onNext,
    tables: data?.listDataSourceTables || [],
    isAddingToExistingModelSet,
  };
}
