import { gql } from '@apollo/client';

export const COMMON_REPORT_TEMPLATE = gql`
  fragment CommonReportTemplate on ReportTemplate {
    id
    projectId
    name
    isBuiltIn
    config
    createdAt
    updatedAt
  }
`;

export const REPORT_TEMPLATES = gql`
  query ReportTemplates {
    reportTemplates {
      ...CommonReportTemplate
    }
  }
  ${COMMON_REPORT_TEMPLATE}
`;

export const REPORT_TEMPLATE = gql`
  query ReportTemplate($where: ReportTemplateWhereInput!) {
    reportTemplate(where: $where) {
      ...CommonReportTemplate
    }
  }
  ${COMMON_REPORT_TEMPLATE}
`;

export const CREATE_REPORT_TEMPLATE = gql`
  mutation CreateReportTemplate($data: CreateReportTemplateInput!) {
    createReportTemplate(data: $data) {
      ...CommonReportTemplate
    }
  }
  ${COMMON_REPORT_TEMPLATE}
`;

export const UPDATE_REPORT_TEMPLATE = gql`
  mutation UpdateReportTemplate(
    $where: ReportTemplateWhereInput!
    $data: UpdateReportTemplateInput!
  ) {
    updateReportTemplate(where: $where, data: $data) {
      ...CommonReportTemplate
    }
  }
  ${COMMON_REPORT_TEMPLATE}
`;

export const DELETE_REPORT_TEMPLATE = gql`
  mutation DeleteReportTemplate($where: ReportTemplateWhereInput!) {
    deleteReportTemplate(where: $where)
  }
`;

export const DUPLICATE_REPORT_TEMPLATE = gql`
  mutation DuplicateReportTemplate($where: ReportTemplateWhereInput!) {
    duplicateReportTemplate(where: $where) {
      ...CommonReportTemplate
    }
  }
  ${COMMON_REPORT_TEMPLATE}
`;
