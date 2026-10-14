import { useMemo, useState, useEffect } from 'react';
import { groupBy, orderBy, flatMap } from 'lodash';
import { message } from 'antd';
import { gql, useMutation } from '@apollo/client';
import Icon from '@/import/icon';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import { CopilotSVG } from '@/utils/svgs';
import { isRecommendedFinished } from '@/hooks/useAskPrompt';
import { useModelSet } from '@/contexts/ModelSetContext';
import {
  ResultQuestion,
  RecommendedQuestionsTaskStatus,
} from '@/apollo/client/graphql/__types__';
import {
  useGetProjectRecommendationQuestionsLazyQuery,
  useGenerateProjectRecommendationQuestionsMutation,
} from '@/apollo/client/graphql/home.generated';

// KDAPT: append more recommended questions to the existing batch instead
// of regenerating from scratch. Defined inline (not via codegen) so we
// don't have to run yarn generate-gql for this small additive change.
const ADD_PROJECT_RECOMMENDATION_QUESTIONS = gql`
  mutation AddProjectRecommendationQuestions {
    addProjectRecommendationQuestions
  }
`;

export interface GroupedQuestion {
  category: string;
  question: string;
  sql: string;
}

const getGroupedQuestions = (
  questions: ResultQuestion[],
): GroupedQuestion[] => {
  const groupedData = groupBy(questions, 'category');
  return orderBy(
    flatMap(groupedData),
    (item) => groupedData[item.category].length, // Sort by number of questions in each category
    'desc',
  );
};

export default function useRecommendedQuestionsInstruction() {
  // KDAPT multi-model: each ModelSet has its own pre-validated questions
  // (with pre-baked SQL targeting that ModelSet's MDL). The previous
  // implementation cached questions in React local state that survived
  // ModelSet switches — clicking a stale question then sent the wrong-model
  // SQL to the engine. We re-key everything off the active ModelSet ID and
  // reset on switch.
  const { active } = useModelSet();
  const activeId = active?.id ?? null;

  const [showRetry, setShowRetry] = useState<boolean>(false);
  const [generating, setGenerating] = useState<boolean>(false);
  const [isRegenerate, setIsRegenerate] = useState<boolean>(false);
  const [
    showRecommendedQuestionsPromptMode,
    setShowRecommendedQuestionsPromptMode,
  ] = useState<boolean>(false);
  const [recommendedQuestions, setRecommendedQuestions] = useState<
    GroupedQuestion[]
  >([]);

  const [fetchRecommendationQuestions, recommendationQuestionsResult] =
    useGetProjectRecommendationQuestionsLazyQuery({
      pollInterval: 2000,
      fetchPolicy: 'network-only',
    });

  // Handle errors via try/catch blocks rather than onError callback
  const [generateProjectRecommendationQuestions] =
    useGenerateProjectRecommendationQuestionsMutation();
  // KDAPT: append-more mutation. Server keeps existing questions and asks
  // the AI service for additional ones (passing existing question texts as
  // `previousQuestions` so it generates DIFFERENT ones). Tracker merges.
  const [addProjectRecommendationQuestions] = useMutation(
    ADD_PROJECT_RECOMMENDATION_QUESTIONS,
  );

  const recommendedQuestionsTask = useMemo(
    () =>
      recommendationQuestionsResult.data?.getProjectRecommendationQuestions ||
      null,
    [recommendationQuestionsResult.data],
  );

  // Refetch + reset state whenever the active ModelSet changes (or first
  // mount). Without the activeId dep this used `[]` and showed stale data
  // from whichever model the page first rendered against.
  useEffect(() => {
    setRecommendedQuestions([]);
    setShowRecommendedQuestionsPromptMode(false);
    setShowRetry(false);
    setIsRegenerate(false);
    setGenerating(false);
    recommendationQuestionsResult.stopPolling();

    const fetchRecommendationQuestionsData = async () => {
      const result = await fetchRecommendationQuestions();
      const data = result.data?.getProjectRecommendationQuestions;
      if (data && isRecommendedFinished(data.status)) {
        if (data.questions.length > 0) {
          setRecommendedQuestions(getGroupedQuestions(data.questions));
          setShowRecommendedQuestionsPromptMode(true);
        }
      }
    };

    fetchRecommendationQuestionsData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId]);

  useEffect(() => {
    if (isRecommendedFinished(recommendedQuestionsTask?.status)) {
      recommendationQuestionsResult.stopPolling();

      if (recommendedQuestionsTask.questions.length === 0) {
        isRegenerate && setShowRetry(true);

        if (
          showRecommendedQuestionsPromptMode &&
          recommendedQuestionsTask.status ===
            RecommendedQuestionsTaskStatus.FAILED
        ) {
          message.error(
            `We couldn't regenerate questions right now. Let's try again later.`,
          );
        }
      } else {
        setIsRegenerate(true);

        // update to recommendedQuestions
        setRecommendedQuestions(
          getGroupedQuestions(recommendedQuestionsTask.questions),
        );
        setShowRecommendedQuestionsPromptMode(true);
      }

      setGenerating(false);
    }
  }, [recommendedQuestionsTask]);

  const onGetRecommendationQuestions = async () => {
    setGenerating(true);
    setIsRegenerate(true);
    try {
      await generateProjectRecommendationQuestions();
      fetchRecommendationQuestions();
    } catch (error) {
      console.error(error);
    }
  };

  // KDAPT: kick off an APPEND generation. Existing questions stay visible
  // while the new batch is generated; tracker merges them in dedup-style.
  const onAddMoreRecommendationQuestions = async () => {
    setGenerating(true);
    setIsRegenerate(true);
    try {
      await addProjectRecommendationQuestions();
      fetchRecommendationQuestions();
    } catch (error) {
      console.error(error);
      message.error("Couldn't add more questions. Try again in a moment.");
      setGenerating(false);
    }
  };

  const buttonProps = useMemo(() => {
    const baseProps = {
      loading: generating,
      onClick: onGetRecommendationQuestions,
    };

    if (showRecommendedQuestionsPromptMode && isRegenerate) {
      return {
        ...baseProps,
        icon: <ReloadOutlined />,
        children: 'Regenerate',
      };
    }

    return {
      ...baseProps,
      icon: showRetry ? (
        <ReloadOutlined />
      ) : (
        <Icon component={CopilotSVG} className="geekblue-6" />
      ),
      children: generating
        ? 'Generating questions'
        : showRetry
          ? 'Retry'
          : 'What could I ask?',
    };
  }, [generating, isRegenerate, showRetry, showRecommendedQuestionsPromptMode]);

  // KDAPT: separate "Add more" button props rendered alongside Regenerate.
  // Disabled while a generation is in flight to avoid race-double-clicks.
  const addMoreButtonProps = useMemo(
    () => ({
      loading: generating,
      onClick: onAddMoreRecommendationQuestions,
      icon: <PlusOutlined />,
      children: generating ? 'Generating…' : 'Add more',
    }),
    [generating],
  );

  return {
    recommendedQuestions,
    generating,
    showRetry,
    showRecommendedQuestionsPromptMode,
    buttonProps,
    addMoreButtonProps,
  };
}
