import Link from 'next/link';
import { useRouter } from 'next/router';
import styled from 'styled-components';
import { Tooltip } from 'antd';
import FunctionOutlined from '@ant-design/icons/FunctionOutlined';
import { Path, MENU_KEY } from '@/utils/enum';
import { InstructionsSVG } from '@/utils/svgs';
import SidebarMenu from '@/components/sidebar/SidebarMenu';

const Layout = styled.div`
  padding: 16px 0;
  position: absolute;
  z-index: 1;
  left: 0;
  top: 0;
  width: 100%;
  background-color: var(--gray-2);
  overflow: hidden;
`;

const RailNav = styled.nav`
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12px 0;
  gap: 4px;
  position: absolute;
  z-index: 1;
  left: 0;
  top: 0;
  width: 100%;
  background-color: var(--gray-2);
`;

const RailLink = styled(Link)<{ $active: boolean }>`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 8px;
  color: ${(p) => (p.$active ? 'var(--geekblue-7)' : 'var(--gray-8)')};
  background: ${(p) => (p.$active ? 'var(--geekblue-1)' : 'transparent')};
  font-size: 18px;
  transition:
    background-color 150ms ease-out,
    color 150ms ease-out;

  &:hover {
    background: var(--gray-4);
    color: var(--gray-10);
  }
`;

const MENU_KEY_MAP = {
  [Path.KnowledgeQuestionSQLPairs]: MENU_KEY.QUESTION_SQL_PAIRS,
  [Path.KnowledgeInstructions]: MENU_KEY.INSTRUCTIONS,
};

const linkStyle = { color: 'inherit', transition: 'none' };

interface Props {
  collapsed?: boolean;
}

export default function Knowledge({ collapsed = false }: Props = {}) {
  const router = useRouter();

  if (collapsed) {
    return (
      <RailNav>
        <Tooltip title="Question-SQL pairs" placement="right">
          <RailLink
            href={Path.KnowledgeQuestionSQLPairs}
            $active={router.pathname === Path.KnowledgeQuestionSQLPairs}
            aria-label="Question-SQL pairs"
          >
            <FunctionOutlined />
          </RailLink>
        </Tooltip>
        <Tooltip title="Instructions" placement="right">
          <RailLink
            href={Path.KnowledgeInstructions}
            $active={router.pathname === Path.KnowledgeInstructions}
            aria-label="Instructions"
          >
            <InstructionsSVG />
          </RailLink>
        </Tooltip>
      </RailNav>
    );
  }

  const menuItems = [
    {
      'data-guideid': 'question-sql-pairs',
      label: (
        <Link style={linkStyle} href={Path.KnowledgeQuestionSQLPairs}>
          Question-SQL pairs
        </Link>
      ),
      icon: <FunctionOutlined />,
      key: MENU_KEY.QUESTION_SQL_PAIRS,
      className: 'pl-4',
    },
    {
      'data-guideid': 'instructions',
      label: (
        <Link style={linkStyle} href={Path.KnowledgeInstructions}>
          Instructions
        </Link>
      ),
      icon: <InstructionsSVG />,
      key: MENU_KEY.INSTRUCTIONS,
      className: 'pl-4',
    },
  ];

  return (
    <Layout>
      <SidebarMenu
        items={menuItems}
        selectedKeys={MENU_KEY_MAP[router.pathname]}
      />
    </Layout>
  );
}
