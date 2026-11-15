import { useRouter } from 'next/router';
import { useParams } from 'next/navigation';
import {
  ComponentRef,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { isEmpty } from 'lodash';
import { message } from 'antd';
import styled from 'styled-components';
import { gql, useMutation, useQuery } from '@apollo/client';
import { useAccess } from '@/contexts/ModelSetContext';
import { Path } from '@/utils/enum';
import useHomeSidebar from '@/hooks/useHomeSidebar';
import SiderLayout from '@/components/layouts/SiderLayout';
import Prompt from '@/components/pages/home/prompt';
import useAskPrompt, {
  getIsFinished,
  canFetchThreadResponse,
  isRecommendedFinished,
} from '@/hooks/useAskPrompt';
import useAdjustAnswer from '@/hooks/useAdjustAnswer';
import useModalAction from '@/hooks/useModalAction';
import PromptThread from '@/components/pages/home/promptThread';
import SaveAsViewModal from '@/components/modals/SaveAsViewModal';
import QuestionSQLPairModal from '@/components/modals/QuestionSQLPairModal';
import AdjustReasoningStepsModal from '@/components/modals/AdjustReasoningStepsModal';
import AdjustSQLModal from '@/components/modals/AdjustSQLModal';
import { getAnswerIsFinished } from '@/components/pages/home/promptThread/TextBasedAnswer';
import { getIsChartFinished } from '@/components/pages/home/promptThread/ChartAnswer';
import { PromptThreadProvider } from '@/components/pages/home/promptThread/store';
import ThreadSettingsModal from '@/components/modals/ThreadSettingsModal';
import {
  useCreateThreadResponseMutation,
  useThreadQuery,
  useThreadResponseLazyQuery,
  useUpdateThreadResponseMutation,
  useGenerateThreadRecommendationQuestionsMutation,
  useGetThreadRecommendationQuestionsLazyQuery,
  useGenerateThreadResponseAnswerMutation,
  useGenerateThreadResponseChartMutation,
  useAdjustThreadResponseChartMutation,
  useGenerateThreadResponseForecastMutation,
} from '@/apollo/client/graphql/home.generated';
import { useCreateViewMutation } from '@/apollo/client/graphql/view.generated';
import {
  AdjustThreadResponseChartInput,
  CreateThreadResponseInput,
  GenerateForecastInput,
  ThreadResponse,
  CreateSqlPairInput,
} from '@/apollo/client/graphql/__types__';
import { useCreateSqlPairMutation } from '@/apollo/client/graphql/sqlPairs.generated';

const GENERATE_THREAD_RESPONSE_NEW_CHART = gql`
  mutation GenerateThreadResponseNewChart($responseId: Int!) {
    generateThreadResponseNewChart(responseId: $responseId) {
      id
    }
  }
`;

const GENERATE_THREAD_RESPONSE_FULL_REPORT = gql`
  mutation GenerateThreadResponseFullReport($responseId: Int!) {
    generateThreadResponseFullReport(responseId: $responseId) {
      id
    }
  }
`;

const ADJUST_THREAD_RESPONSE_NEW_CHART = gql`
  mutation AdjustThreadResponseNewChart(
    $responseId: Int!
    $data: AdjustThreadResponseChartInput!
  ) {
    adjustThreadResponseNewChart(responseId: $responseId, data: $data) {
      id
    }
  }
`;

// Shown instead of the follow-up box on someone else's thread.
const ReadOnlyThreadNote = styled.div`
  position: fixed;
  width: 680px;
  left: 50%;
  margin-left: calc(-340px + 133px);
  bottom: 18px;
  padding: 12px 16px;
  border-radius: 8px;
  border: 1px solid var(--gray-5);
  background: var(--gray-2);
  color: var(--gray-8);
  font-size: 13px;
  text-align: center;
  z-index: 999;
`;

const getThreadResponseIsFinished = (threadResponse: ThreadResponse) => {
  const {
    answerDetail,
    breakdownDetail,
    chartDetail,
    newChartDetail,
    forecastDetail,
  } = threadResponse || {};
  const fullReportDetail = (threadResponse as any)?.fullReportDetail;
  const drillDownDetail = (threadResponse as any)?.drillDownDetail;
  // it means it's the old data before support text based answer
  const isBreakdownOnly = answerDetail === null && !isEmpty(breakdownDetail);

  // false make it keep polling when the text based answer is default needed.
  let isAnswerFinished = isBreakdownOnly ? null : false;
  let isChartFinished = null;
  let isNewChartFinished = null;
  let isForecastFinished = null;
  let isFullReportFinished = null;
  let isDrillDownFinished = null;

  // answerDetail status can be FAILED before getting queryId from Wren AI adapter
  if (answerDetail?.queryId || answerDetail?.status) {
    isAnswerFinished = getAnswerIsFinished(answerDetail?.status);
  }

  if (chartDetail?.queryId) {
    isChartFinished = getIsChartFinished(chartDetail?.status);
  }

  if (newChartDetail?.queryId) {
    isNewChartFinished = getIsChartFinished(newChartDetail?.status);
  }

  if ((forecastDetail as any)?.queryId) {
    const s = ((forecastDetail as any)?.status || '').toUpperCase();
    isForecastFinished = s === 'FINISHED' || s === 'FAILED' || s === 'STOPPED';
  }

  if (fullReportDetail?.queryId) {
    const s = (fullReportDetail?.status || '').toUpperCase();
    isFullReportFinished =
      s === 'FINISHED' || s === 'FAILED' || s === 'STOPPED';
  }

  if (drillDownDetail?.queryId) {
    const s = (drillDownDetail?.status || '').toUpperCase();
    isDrillDownFinished = s === 'FINISHED' || s === 'FAILED' || s === 'STOPPED';
  }

  // if equal false, it means it has task & the task is not finished
  return (
    isAnswerFinished !== false &&
    isChartFinished !== false &&
    isNewChartFinished !== false &&
    isForecastFinished !== false &&
    isFullReportFinished !== false &&
    isDrillDownFinished !== false
  );
};

export default function HomeThread() {
  const $prompt = useRef<ComponentRef<typeof Prompt>>(null);
  const router = useRouter();
  const params = useParams();
  const homeSidebar = useHomeSidebar();
  const threadId = useMemo(() => Number(params?.id) || null, [params]);
  const askPrompt = useAskPrompt(threadId);
  const adjustAnswer = useAdjustAnswer(threadId);
  const saveAsViewModal = useModalAction();
  const questionSqlPairModal = useModalAction();
  const adjustReasoningStepsModal = useModalAction();
  const adjustSqlModal = useModalAction();

  const settingsOpen = useMemo(() => {
    const q: any = (router as any)?.query || {};
    return q.settings === '1' || q.settings === 1 || q.settings === true;
  }, [router]);

  const closeSettings = useCallback(() => {
    const { pathname, query } = router as any;
    const nextQuery = { ...query } as any;
    delete nextQuery.settings;
    (router as any).push({ pathname, query: nextQuery }, undefined, {
      shallow: true,
    });
  }, [router]);

  const [showRecommendedQuestions, setShowRecommendedQuestions] =
    useState<boolean>(false);

  const [createViewMutation, { loading: creating }] = useCreateViewMutation({
    onError: (error) => console.error(error),
    onCompleted: () => message.success('Successfully created view.'),
  });

  // Thread ownership flags (kept out of the generated THREAD document).
  const threadAccessQuery = useQuery(
    gql`
      query ThreadAccess($threadId: Int!) {
        thread(threadId: $threadId) {
          id
          canEdit
          canManage
        }
      }
    `,
    {
      variables: { threadId },
      skip: threadId === null,
      fetchPolicy: 'cache-and-network',
    },
  );
  const { can } = useAccess();
  const threadCanEdit =
    (threadAccessQuery.data?.thread?.canEdit as boolean | undefined) ?? true;

  const { data, updateQuery: updateThreadQuery } = useThreadQuery({
    variables: { threadId },
    fetchPolicy: 'cache-and-network',
    notifyOnNetworkStatusChange: true,
    returnPartialData: true,
    skip: threadId === null,
    onError: () => router.push(Path.Home),
  });
  const [createThreadResponse] = useCreateThreadResponseMutation({
    onError: (error) => console.error(error),
    onCompleted(next) {
      const nextResponse = next.createThreadResponse;
      updateThreadQuery((prev) => {
        return {
          ...prev,
          thread: {
            ...prev.thread,
            responses: [...prev.thread.responses, nextResponse],
          },
        };
      });
    },
  });
  const [updateThreadResponse, { loading: threadResponseUpdating }] =
    useUpdateThreadResponseMutation({
      onError: (error) => console.error(error),
      onCompleted: (data) => {
        message.success('Successfully updated the SQL statement');
        // trigger generate answer after sql statement updated
        onGenerateThreadResponseAnswer(data.updateThreadResponse.id);
      },
    });
  const [fetchThreadResponse, threadResponseResult] =
    useThreadResponseLazyQuery({
      pollInterval: 1000,
      onCompleted(next) {
        const nextResponse = next.threadResponse;
        updateThreadQuery((prev) => ({
          ...prev,
          thread: {
            ...prev.thread,
            responses: prev.thread.responses.map((response) =>
              response.id === nextResponse.id ? nextResponse : response,
            ),
          },
        }));
      },
    });

  const [generateThreadRecommendationQuestions] =
    useGenerateThreadRecommendationQuestionsMutation({
      onError: (error) => console.error(error),
    });

  const [
    fetchThreadRecommendationQuestions,
    threadRecommendationQuestionsResult,
  ] = useGetThreadRecommendationQuestionsLazyQuery({
    pollInterval: 1000,
  });

  const [generateThreadResponseAnswer] =
    useGenerateThreadResponseAnswerMutation({
      onError: (error) => console.error(error),
    });

  const [generateThreadResponseChart] = useGenerateThreadResponseChartMutation({
    onError: (error) => console.error(error),
  });
  const [adjustThreadResponseChart] = useAdjustThreadResponseChartMutation({
    onError: (error) => console.error(error),
  });
  const [generateThreadResponseNewChart] = useMutation(
    GENERATE_THREAD_RESPONSE_NEW_CHART,
    {
      onError: (error) => console.error(error),
    },
  );
  const [adjustThreadResponseNewChart] = useMutation(
    ADJUST_THREAD_RESPONSE_NEW_CHART,
    {
      onError: (error) => console.error(error),
    },
  );
  const [generateThreadResponseForecast] =
    useGenerateThreadResponseForecastMutation({
      onError: (error) => console.error(error),
    });
  const [generateThreadResponseFullReport] = useMutation(
    GENERATE_THREAD_RESPONSE_FULL_REPORT,
    {
      onError: (error) => console.error(error),
    },
  );

  const [createSqlPairMutation, { loading: createSqlPairLoading }] =
    useCreateSqlPairMutation({
      refetchQueries: ['SqlPairs'],
      awaitRefetchQueries: true,
      onError: (error) => console.error(error),
      onCompleted: () => {
        message.success('Successfully created question-sql pair.');
      },
    });

  const thread = data?.thread || null;
  const responses = thread?.responses || [];
  const pollingResponse = useMemo(
    () => threadResponseResult.data?.threadResponse || null,
    [threadResponseResult.data],
  );
  const isPollingResponseFinished = useMemo(
    () => getThreadResponseIsFinished(pollingResponse),
    [pollingResponse],
  );

  const onFixSQLStatement = async (responseId: number, sql: string) => {
    await updateThreadResponse({
      variables: { where: { id: responseId }, data: { sql } },
    });
  };

  const onGenerateThreadResponseAnswer = async (responseId: number) => {
    await generateThreadResponseAnswer({ variables: { responseId } });
    fetchThreadResponse({ variables: { responseId } });
  };

  const onGenerateThreadResponseNewChart = async (responseId: number) => {
    await generateThreadResponseNewChart({ variables: { responseId } });
    fetchThreadResponse({ variables: { responseId } });
  };

  const onGenerateThreadResponseForecast = async (
    responseId: number,
    data: GenerateForecastInput,
  ) => {
    await generateThreadResponseForecast({ variables: { responseId, data } });
    fetchThreadResponse({ variables: { responseId } });
  };

  const onGenerateThreadResponseFullReport = async (responseId: number) => {
    await generateThreadResponseFullReport({ variables: { responseId } });
    fetchThreadResponse({ variables: { responseId } });
  };

  const onAdjustThreadResponseNewChart = async (
    responseId: number,
    data: AdjustThreadResponseChartInput,
  ) => {
    await adjustThreadResponseNewChart({ variables: { responseId, data } });
    fetchThreadResponse({ variables: { responseId } });
  };

  const onGenerateThreadResponseChart = async (responseId: number) => {
    await generateThreadResponseChart({ variables: { responseId } });
    fetchThreadResponse({ variables: { responseId } });
  };

  const onAdjustThreadResponseChart = async (
    responseId: number,
    data: AdjustThreadResponseChartInput,
  ) => {
    await adjustThreadResponseChart({
      variables: { responseId, data },
    });
    fetchThreadResponse({ variables: { responseId } });
  };

  const onGenerateThreadRecommendedQuestions = async () => {
    await generateThreadRecommendationQuestions({ variables: { threadId } });
    fetchThreadRecommendationQuestions({ variables: { threadId } });
  };

  const handleUnfinishedTasks = useCallback(
    (responses: ThreadResponse[]) => {
      // unfinished asking task
      const unfinishedAskingResponse = (responses || []).find(
        (response) =>
          response?.askingTask && !getIsFinished(response?.askingTask?.status),
      );
      if (unfinishedAskingResponse) {
        askPrompt.onFetching(unfinishedAskingResponse?.askingTask?.queryId);
        return;
      }

      // unfinished thread response
      const unfinishedThreadResponse = (responses || []).find(
        (response) => !getThreadResponseIsFinished(response),
      );

      if (unfinishedThreadResponse) {
        const shouldPollByAskingTask = canFetchThreadResponse(
          unfinishedThreadResponse?.askingTask,
        );
        const isTextAnswerInProgress = Boolean(
          unfinishedThreadResponse?.answerDetail?.status,
        );
        const isForecastInProgress = Boolean(
          (unfinishedThreadResponse as any)?.forecastDetail?.queryId &&
            !['FINISHED', 'FAILED', 'STOPPED'].includes(
              (
                (unfinishedThreadResponse as any)?.forecastDetail?.status || ''
              ).toUpperCase(),
            ),
        );
        const isFullReportInProgress = Boolean(
          (unfinishedThreadResponse as any)?.fullReportDetail?.queryId &&
            !['FINISHED', 'FAILED', 'STOPPED'].includes(
              (
                (unfinishedThreadResponse as any)?.fullReportDetail?.status ||
                ''
              ).toUpperCase(),
            ),
        );
        const isDrillDownInProgress = Boolean(
          (unfinishedThreadResponse as any)?.drillDownDetail?.queryId &&
            !['FINISHED', 'FAILED', 'STOPPED'].includes(
              (
                (unfinishedThreadResponse as any)?.drillDownDetail?.status || ''
              ).toUpperCase(),
            ),
        );
        if (
          shouldPollByAskingTask ||
          isTextAnswerInProgress ||
          isForecastInProgress ||
          isFullReportInProgress ||
          isDrillDownInProgress
        ) {
          fetchThreadResponse({
            variables: { responseId: unfinishedThreadResponse.id },
          });
        }
      }
    },
    [askPrompt, fetchThreadResponse],
  );

  // store thread questions for instant recommended questions
  const storeQuestionsToAskPrompt = useCallback(
    (responses: ThreadResponse[]) => {
      const questions = responses.flatMap((res) => res.question || []);
      if (questions) askPrompt.onStoreThreadQuestions(questions);
    },
    [askPrompt],
  );

  // stop all requests when change thread
  useEffect(() => {
    if (threadId !== null) {
      fetchThreadRecommendationQuestions({ variables: { threadId } });
      setShowRecommendedQuestions(true);
    }
    return () => {
      askPrompt.onStopPolling();
      threadResponseResult.stopPolling();
      threadRecommendationQuestionsResult.stopPolling();
      $prompt.current?.close();
    };
  }, [threadId]);

  // initialize asking task
  useEffect(() => {
    if (!responses) return;
    handleUnfinishedTasks(responses);
    storeQuestionsToAskPrompt(responses);
  }, [responses]);

  useEffect(() => {
    if (isPollingResponseFinished) {
      threadResponseResult.stopPolling();
      setShowRecommendedQuestions(true);
    }
  }, [isPollingResponseFinished]);

  const recommendedQuestions = useMemo(
    () =>
      threadRecommendationQuestionsResult.data
        ?.getThreadRecommendationQuestions || null,
    [threadRecommendationQuestionsResult.data],
  );

  useEffect(() => {
    if (isRecommendedFinished(recommendedQuestions?.status)) {
      threadRecommendationQuestionsResult.stopPolling();
    }
  }, [recommendedQuestions]);

  const onCreateResponse = async (payload: CreateThreadResponseInput) => {
    try {
      askPrompt.onStopPolling();

      const threadId = thread.id;
      await createThreadResponse({
        variables: { threadId, data: payload },
      });
      setShowRecommendedQuestions(false);
    } catch (error) {
      console.error(error);
    }
  };

  const providerValue = {
    data: thread,
    access: {
      canEdit: threadCanEdit,
      canAnalyze: can('analyze'),
      canModel: can('model'),
    },
    recommendedQuestions,
    showRecommendedQuestions,
    preparation: {
      askingStreamTask: askPrompt.data?.askingStreamTask,
      onStopAskingTask: askPrompt.onStop,
      onReRunAskingTask: askPrompt.onReRun,
      onStopAdjustTask: adjustAnswer.onStop,
      onReRunAdjustTask: adjustAnswer.onReRun,
      onFixSQLStatement,
      fixStatementLoading: threadResponseUpdating,
    },
    onOpenSaveAsViewModal: saveAsViewModal.openModal,
    onSelectRecommendedQuestion: onCreateResponse,
    onGenerateThreadRecommendedQuestions: onGenerateThreadRecommendedQuestions,
    onGenerateTextBasedAnswer: onGenerateThreadResponseAnswer,
    onGenerateChartAnswer: onGenerateThreadResponseChart,
    onGenerateNewChartAnswer: onGenerateThreadResponseNewChart,
    onGenerateForecastAnswer: onGenerateThreadResponseForecast,
    onGenerateFullReportAnswer: onGenerateThreadResponseFullReport,
    onAdjustChartAnswer: onAdjustThreadResponseChart,
    onAdjustNewChartAnswer: onAdjustThreadResponseNewChart,
    onOpenSaveToKnowledgeModal: questionSqlPairModal.openModal,
    onOpenAdjustReasoningStepsModal: adjustReasoningStepsModal.openModal,
    onOpenAdjustSQLModal: adjustSqlModal.openModal,
  };

  return (
    <SiderLayout loading={false} sidebar={homeSidebar}>
      <PromptThreadProvider value={providerValue}>
        <PromptThread />
      </PromptThreadProvider>

      <div className="py-12" />
      {threadCanEdit ? (
        <Prompt
          ref={$prompt}
          {...askPrompt}
          onCreateResponse={onCreateResponse}
        />
      ) : (
        <ReadOnlyThreadNote>
          You can explore these answers, but only the person who started this
          thread can add questions to it.{' '}
          {can('ask') && (
            <a onClick={() => router.push(Path.Home)}>Start your own thread</a>
          )}
        </ReadOnlyThreadNote>
      )}
      <SaveAsViewModal
        {...saveAsViewModal.state}
        loading={creating}
        onClose={saveAsViewModal.closeModal}
        onSubmit={async (values) => {
          await createViewMutation({
            variables: { data: values },
          });
        }}
      />
      <ThreadSettingsModal
        open={Boolean(settingsOpen)}
        threadId={threadId}
        onClose={closeSettings}
        onSaved={() => {}}
      />
      <QuestionSQLPairModal
        {...questionSqlPairModal.state}
        onClose={questionSqlPairModal.closeModal}
        loading={createSqlPairLoading}
        onSubmit={async ({ data }: { data: CreateSqlPairInput }) => {
          await createSqlPairMutation({ variables: { data } });
        }}
      />

      <AdjustReasoningStepsModal
        {...adjustReasoningStepsModal.state}
        onClose={adjustReasoningStepsModal.closeModal}
        loading={adjustAnswer.loading}
        onSubmit={async (values) => {
          await adjustAnswer.onAdjustReasoningSteps(
            values.responseId,
            values.data,
          );
        }}
      />

      <AdjustSQLModal
        {...adjustSqlModal.state}
        onClose={adjustSqlModal.closeModal}
        loading={adjustAnswer.loading}
        onSubmit={async (values) =>
          await adjustAnswer.onAdjustSQL(values.responseId, values.sql)
        }
      />
    </SiderLayout>
  );
}
