import { useEffect, useMemo, useState } from 'react';
import { isEmpty, debounce } from 'lodash';
import clsx from 'clsx';
import { Button, Typography, Tabs, Tag, Tooltip } from 'antd';
import styled from 'styled-components';
import CheckCircleFilled from '@ant-design/icons/CheckCircleFilled';
import CodeFilled from '@ant-design/icons/CodeFilled';
import PieChartFilled from '@ant-design/icons/PieChartFilled';
import MessageOutlined from '@ant-design/icons/MessageOutlined';
import ShareAltOutlined from '@ant-design/icons/ShareAltOutlined';
import FileTextOutlined from '@ant-design/icons/FileTextOutlined';
import ApartmentOutlined from '@ant-design/icons/ApartmentOutlined';
import { RobotSVG } from '@/utils/svgs';
import { ANSWER_TAB_KEYS } from '@/utils/enum';
import { canGenerateAnswer } from '@/hooks/useAskPrompt';
import usePromptThreadStore, { useThreadAccess } from './store';
import { RecommendedQuestionsProps } from '@/components/pages/home/promptThread';
import RecommendedQuestions, {
  getRecommendedQuestionProps,
} from '@/components/pages/home/RecommendedQuestions';
import ViewBlock from '@/components/pages/home/promptThread/ViewBlock';
import ViewSQLTabContent from '@/components/pages/home/promptThread/ViewSQLTabContent';
import TextBasedAnswer, {
  getAnswerIsFinished,
} from '@/components/pages/home/promptThread/TextBasedAnswer';
import ChartAnswer from '@/components/pages/home/promptThread/ChartAnswer';
import NewChartAnswer from '@/components/pages/home/promptThread/NewChartAnswer';
import ForecastAnswer from '@/components/pages/home/promptThread/ForecastAnswer';
import ReportAnswer from '@/components/pages/home/promptThread/ReportAnswer';
import FullReportAnswer from '@/components/pages/home/promptThread/FullReportAnswer';
import DrillDownAnswer from '@/components/pages/home/promptThread/DrillDownAnswer';
import Preparation from '@/components/pages/home/preparation';
import {
  AskingTaskStatus,
  ThreadResponse,
  ThreadResponseAnswerDetail,
  ThreadResponseAnswerStatus,
  ThreadResponseAdjustment,
  ThreadResponseAdjustmentType,
} from '@/apollo/client/graphql/__types__';
import type {
  SmartChartAggregation,
  SmartChartStyle,
} from '@/components/charts/smartChartTypes';
import type { DataTablePivotConfig } from '@/components/report/types';

// Cross-tab chart sync: the user's runtime picks in the Charts tab
// (style/x/y/agg/series) flow up into AnswerResult and then sideways into
// ReportAnswer, where they overlay any CHART_VISX section in the chosen
// template. The saved template is never mutated — only the in-memory render.
export interface ChartOverride {
  style?: SmartChartStyle;
  xAxis?: string;
  yAxis?: string;
  aggregation?: SmartChartAggregation;
  seriesField?: string;
  /** Optional CSS color override applied to single-series charts. */
  color?: string;
}

// Cross-tab data-table sync. The data preview's S2DataTable maintains its
// own runtime pivot config (auto-suggested by AI or hand-edited). This
// override carries that to the Report tab so its DATA_TABLE sections can
// render in the same pivot/flat mode as the data preview.
export interface PivotOverride {
  mode?: 'flat' | 'pivot';
  pivot?: DataTablePivotConfig | null;
}

const { Title, Text } = Typography;

const adjustmentType = {
  [ThreadResponseAdjustmentType.APPLY_SQL]: 'User-provided SQL applied',
  [ThreadResponseAdjustmentType.REASONING]: 'Reasoning steps adjusted',
};

const knowledgeTooltip = (
  <>
    Store this answer as a Question-SQL pair to help Wren AI improve SQL
    generation.
    <br />
    <Typography.Link
      className="gray-1 underline"
      href="https://docs.getwren.ai/oss/guide/knowledge/question-sql-pairs#save-to-knowledge"
      target="_blank"
      rel="noopener noreferrer"
    >
      Learn more
    </Typography.Link>
  </>
);

const StyledTabs = styled(Tabs)`
  .ant-tabs-nav {
    margin-bottom: 0;
  }

  .ant-tabs-content-holder {
    border-left: 1px var(--gray-4) solid;
    border-right: 1px var(--gray-4) solid;
    border-bottom: 1px var(--gray-4) solid;
  }

  .ant-tabs-tab {
    .ant-typography {
      color: var(--gray-6);
    }

    [aria-label='check-circle'] {
      color: var(--gray-5);
    }

    [aria-label='code'] {
      color: var(--gray-5);
    }

    [aria-label='pie-chart'] {
      color: var(--gray-5);
    }

    &.ant-tabs-tab-active {
      .ant-typography {
        color: var(--gray-8);
      }

      [aria-label='check-circle'] {
        color: var(--green-5);
      }

      [aria-label='code'] {
        color: var(--geekblue-5);
      }

      [aria-label='pie-chart'] {
        color: var(--gold-6);
      }

      .adm-beta-tag {
        background-color: var(--geekblue-2);
        color: var(--geekblue-5);
      }
    }

    .adm-beta-tag {
      padding: 0 4px;
      line-height: 18px;
      margin: 0 0 0 6px;
      border-radius: 2px;
      background-color: var(--gray-5);
      color: white;
      border: none;
    }
  }
`;

export interface Props {
  motion: boolean;
  threadResponse: ThreadResponse;
  isLastThreadResponse: boolean;
  onInitPreviewDone: () => void;
}

const QuestionTitle = (props) => {
  const { question, className } = props;
  return (
    <Title
      className={clsx('d-flex bg-gray-1 rounded mt-0', className)}
      level={4}
    >
      <MessageOutlined className="geekblue-5 mt-1 mr-3" />
      <Text className="text-medium gray-8">{question}</Text>
    </Title>
  );
};

const renderRecommendedQuestions = (
  isLastThreadResponse: boolean,
  recommendedQuestionProps,
  onSelect: RecommendedQuestionsProps['onSelect'],
) => {
  if (!isLastThreadResponse || !recommendedQuestionProps.show) return null;

  return (
    <RecommendedQuestions
      className="mt-5 mb-4"
      {...recommendedQuestionProps.state}
      onSelect={onSelect}
    />
  );
};

const AdjustmentInformation = (props: {
  adjustment: ThreadResponseAdjustment;
}) => {
  const { adjustment } = props;

  return (
    <div className="rounded bg-gray-3 gray-6 py-2 px-3 mb-2">
      <div className="d-flex align-center gx-2">
        <ShareAltOutlined className="gray-7" />
        <div className="flex-grow-1 gray-7">
          Adjusted answer
          <Tag className="gray-6 border border-gray-5 bg-gray-3 ml-3 text-medium">
            {adjustmentType[adjustment.type]}
          </Tag>
        </div>
      </div>
    </div>
  );
};

const isNeedGenerateAnswer = (answerDetail: ThreadResponseAnswerDetail) => {
  const isFinished = getAnswerIsFinished(answerDetail?.status);
  // it means the background task has not started yet, but answer is pending for generating
  const isProcessing = [
    ThreadResponseAnswerStatus.NOT_STARTED,
    ThreadResponseAnswerStatus.PREPROCESSING,
    ThreadResponseAnswerStatus.FETCHING_DATA,
  ].includes(answerDetail?.status);
  return answerDetail?.queryId === null && !isFinished && !isProcessing;
};

export default function AnswerResult(props: Props) {
  const { threadResponse, isLastThreadResponse } = props;
  const [activeTabKey, setActiveTabKey] = useState<string>(
    ANSWER_TAB_KEYS.ANSWER,
  );
  // Per-response chart picks shared between the Charts tab and the Report tab.
  const [chartOverride, setChartOverride] = useState<ChartOverride | null>(
    null,
  );
  // Per-response pivot picks from the data preview (Answer tab → Report tab).
  const [pivotOverride, setPivotOverride] = useState<PivotOverride | null>(
    null,
  );

  const {
    onOpenSaveAsViewModal,
    onGenerateThreadRecommendedQuestions,
    onGenerateTextBasedAnswer,
    onGenerateChartAnswer,
    onOpenSaveToKnowledgeModal,
    // recommend questions
    recommendedQuestions,
    showRecommendedQuestions,
    onSelectRecommendedQuestion,
    preparation,
  } = usePromptThreadStore();
  const { canEdit, canModel } = useThreadAccess();

  const {
    askingTask,
    adjustmentTask,
    answerDetail,
    breakdownDetail,
    id,
    question,
    sql,
    view,
    adjustment,
  } = threadResponse;

  const resultStyle = isLastThreadResponse
    ? { minHeight: 'calc(100vh - (194px))' }
    : null;

  const isAdjustment = !!adjustment;

  const recommendedQuestionProps = getRecommendedQuestionProps(
    recommendedQuestions,
    showRecommendedQuestions,
  );

  const isAnswerPrepared = !!answerDetail?.queryId || !!answerDetail?.status;
  const isBreakdownOnly = useMemo(() => {
    // we support rendering different types of answers now, so we need to check if it's old data.
    // existing thread response's answerDetail is null.
    return answerDetail === null && !isEmpty(breakdownDetail);
  }, [answerDetail, breakdownDetail]);

  // initialize generate answer
  useEffect(() => {
    if (isBreakdownOnly) return;
    if (
      canGenerateAnswer(askingTask, adjustmentTask) &&
      isNeedGenerateAnswer(answerDetail)
    ) {
      const debouncedGenerateAnswer = debounce(
        () => {
          onGenerateTextBasedAnswer(id);
          onGenerateThreadRecommendedQuestions();
        },
        250,
        { leading: false, trailing: true },
      );
      debouncedGenerateAnswer();

      return () => {
        debouncedGenerateAnswer.cancel();
      };
    }
  }, [
    isBreakdownOnly,
    askingTask?.status,
    adjustmentTask?.status,
    answerDetail?.status,
  ]);

  const onTabClick = (activeKey: string) => {
    setActiveTabKey(activeKey);
    if (activeKey === ANSWER_TAB_KEYS.CHART && !threadResponse.chartDetail) {
      onGenerateChartAnswer(id);
    }
  };

  const enableNewChartsTab =
    process.env.NEXT_PUBLIC_NEW_CHARTS_TAB_ENABLED === 'true';
  const enableForecastTab = process.env.NEXT_PUBLIC_FORECAST_ENABLED === 'true';
  const enableReportTab = process.env.NEXT_PUBLIC_REPORT_TAB_ENABLED === 'true';
  const enableFullReportTab =
    process.env.NEXT_PUBLIC_FULL_REPORT_TAB_ENABLED === 'true';
  const enableDrillDownTab =
    process.env.NEXT_PUBLIC_DRILL_DOWN_ENABLED === 'true';

  const showAnswerTabs =
    askingTask?.status === AskingTaskStatus.FINISHED ||
    isAnswerPrepared ||
    isBreakdownOnly;

  useEffect(() => {
    if (isBreakdownOnly && activeTabKey === ANSWER_TAB_KEYS.ANSWER) {
      setActiveTabKey(ANSWER_TAB_KEYS.VIEW_SQL);
    }
  }, [isBreakdownOnly, activeTabKey]);

  return (
    <div style={resultStyle} data-jsid="answerResult">
      {isAdjustment && <AdjustmentInformation adjustment={adjustment} />}
      <QuestionTitle className="mb-4" question={question} />
      <Preparation
        className="mb-3"
        {...preparation}
        data={threadResponse}
        minimized={isAnswerPrepared}
      />
      {showAnswerTabs && (
        <>
          <StyledTabs
            type="card"
            size="small"
            activeKey={activeTabKey}
            onTabClick={onTabClick}
            items={[
              !isBreakdownOnly && {
                key: ANSWER_TAB_KEYS.ANSWER,
                label: (
                  <div className="select-none">
                    <CheckCircleFilled className="mr-2" />
                    <Text>Answer</Text>
                  </div>
                ),
                children: (
                  <TextBasedAnswer
                    {...props}
                    onPivotChange={setPivotOverride}
                  />
                ),
              },
              {
                key: ANSWER_TAB_KEYS.VIEW_SQL,
                label: (
                  <div className="select-none">
                    <CodeFilled className="mr-2" />
                    <Text>View SQL</Text>
                  </div>
                ),
                children: <ViewSQLTabContent {...props} />,
              },
              {
                key: ANSWER_TAB_KEYS.CHART,
                label: (
                  <div className="select-none">
                    <PieChartFilled className="mr-2" />
                    <Text>
                      Chart<Tag className="adm-beta-tag">Beta</Tag>
                    </Text>
                  </div>
                ),
                children: <ChartAnswer {...props} />,
              },
              enableNewChartsTab && {
                key: ANSWER_TAB_KEYS.NEW_CHART,
                label: (
                  <div className="select-none">
                    <PieChartFilled className="mr-2" />
                    <Text>Charts</Text>
                  </div>
                ),
                children: (
                  <NewChartAnswer {...props} onChartChange={setChartOverride} />
                ),
              },
              enableForecastTab && {
                key: ANSWER_TAB_KEYS.FORECAST,
                label: (
                  <div className="select-none">
                    <PieChartFilled className="mr-2" />
                    <Text>Forecast</Text>
                  </div>
                ),
                children: <ForecastAnswer {...props} />,
              },
              enableReportTab && {
                key: ANSWER_TAB_KEYS.REPORT,
                label: (
                  <div className="select-none">
                    <FileTextOutlined className="mr-2" />
                    <Text>Dash Reports</Text>
                  </div>
                ),
                children: (
                  <ReportAnswer
                    {...props}
                    chartOverride={chartOverride}
                    pivotOverride={pivotOverride}
                  />
                ),
              },
              enableFullReportTab && {
                key: ANSWER_TAB_KEYS.FULL_REPORT,
                label: (
                  <div className="select-none">
                    <FileTextOutlined className="mr-2" />
                    <Text>Full Report</Text>
                  </div>
                ),
                children: <FullReportAnswer {...props} />,
              },
              enableDrillDownTab && {
                key: ANSWER_TAB_KEYS.DRILL_DOWN,
                label: (
                  <div className="select-none">
                    <ApartmentOutlined className="mr-2" />
                    <Text>
                      Drill Down<Tag className="adm-beta-tag">Beta</Tag>
                    </Text>
                  </div>
                ),
                children: <DrillDownAnswer {...props} />,
              },
            ].filter(Boolean)}
          />
          <div className="mt-2 d-flex align-center">
            {canModel && (
              <Tooltip
                overlayInnerStyle={{ width: 'max-content' }}
                placement="topLeft"
                title={knowledgeTooltip}
              >
                <Button
                  type="link"
                  size="small"
                  className="mr-2"
                  onClick={() =>
                    onOpenSaveToKnowledgeModal(
                      {
                        question:
                          threadResponse?.askingTask?.rephrasedQuestion ||
                          question,
                        sql,
                      },
                      { isCreateMode: true },
                    )
                  }
                  data-guideid="save-to-knowledge"
                >
                  <div className="d-flex align-center">
                    <RobotSVG className="mr-2" />
                    Save to knowledge
                  </div>
                </Button>
              </Tooltip>
            )}
            {(canModel || !!view) && (
              <ViewBlock
                view={view}
                onClick={() => onOpenSaveAsViewModal({ sql, responseId: id })}
              />
            )}
          </div>
          {renderRecommendedQuestions(
            isLastThreadResponse && canEdit,
            recommendedQuestionProps,
            onSelectRecommendedQuestion,
          )}
        </>
      )}
    </div>
  );
}
