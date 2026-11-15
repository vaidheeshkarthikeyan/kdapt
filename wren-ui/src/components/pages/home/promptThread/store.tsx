import { useEffect } from 'react';
import useStoreContext, { STORE } from '@/hooks/useStoreContext';
import {
  AdjustThreadResponseChartInput,
  DetailedThread,
  GenerateForecastInput,
  RecommendedQuestionsTask,
  ThreadResponse,
} from '@/apollo/client/graphql/__types__';
import { SelectQuestionProps } from '@/components/pages/home/RecommendedQuestions';

// What the signed-in user may do in this thread (role + thread ownership).
// The server enforces the same rules; these only hide unusable controls.
export type ThreadAccessFlags = {
  canEdit: boolean; // follow-ups, adjust answers/charts (owner or analyst+)
  canAnalyze: boolean; // pin to dashboard, save reports, edit SQL
  canModel: boolean; // save to knowledge, save as view
};

export type IPromptThreadStore = {
  data: DetailedThread;
  access?: ThreadAccessFlags;
  recommendedQuestions: RecommendedQuestionsTask;
  showRecommendedQuestions: boolean;
  preparation: {
    askingStreamTask?: string;
    onStopAskingTask?: (queryId?: string) => Promise<void>;
    onStopAdjustTask?: (queryId?: string) => Promise<void>;
    onReRunAskingTask?: (threadResponse: ThreadResponse) => Promise<void>;
    onReRunAdjustTask?: (threadResponse: ThreadResponse) => Promise<void>;
    onFixSQLStatement?: (responseId: number, sql: string) => Promise<void>;
    fixStatementLoading?: boolean;
  };
  onOpenSaveAsViewModal: (data: { sql: string; responseId: number }) => void;
  onSelectRecommendedQuestion: ({
    question,
    sql,
  }: SelectQuestionProps) => Promise<void>;
  onGenerateThreadRecommendedQuestions: () => Promise<void>;
  onGenerateTextBasedAnswer: (responseId: number) => Promise<void>;
  onGenerateChartAnswer: (responseId: number) => Promise<void>;
  onGenerateNewChartAnswer: (responseId: number) => Promise<void>;
  onGenerateForecastAnswer: (
    responseId: number,
    data: GenerateForecastInput,
  ) => Promise<void>;
  onGenerateFullReportAnswer: (responseId: number) => Promise<void>;
  onAdjustChartAnswer: (
    responseId: number,
    data: AdjustThreadResponseChartInput,
  ) => Promise<void>;
  onAdjustNewChartAnswer: (
    responseId: number,
    data: AdjustThreadResponseChartInput,
  ) => Promise<void>;
  onOpenSaveToKnowledgeModal: (
    data: { sql: string; question: string },
    payload: { isCreateMode: boolean },
  ) => void;
  onOpenAdjustReasoningStepsModal: (data: {
    responseId: number;
    retrievedTables: string[];
    sqlGenerationReasoning: string;
  }) => void;
  onOpenAdjustSQLModal: (data: { responseId: number; sql: string }) => void;
};

// Register store provider
export const PromptThreadProvider = (props: {
  children: React.ReactNode;
  value: IPromptThreadStore;
}) => {
  const storeContext = useStoreContext();
  const PromptThreadContext = storeContext.createStore(STORE.PROMPT_THREAD);
  // clear store when unmount
  useEffect(() => {
    return () => storeContext.clearStore(STORE.PROMPT_THREAD);
  }, []);
  return (
    <PromptThreadContext.Provider value={props.value}>
      {props.children}
    </PromptThreadContext.Provider>
  );
};

/** Access flags for the current thread; everything allowed if not provided. */
export function useThreadAccess(): ThreadAccessFlags {
  const store = useStoreContext().useStore(STORE.PROMPT_THREAD) as
    | IPromptThreadStore
    | undefined;
  return {
    canEdit: store?.access?.canEdit ?? true,
    canAnalyze: store?.access?.canAnalyze ?? true,
    canModel: store?.access?.canModel ?? true,
  };
}

// Use store
export default function usePromptThreadStore() {
  const storeContext = useStoreContext();
  return storeContext.useStore(STORE.PROMPT_THREAD) as IPromptThreadStore;
}
