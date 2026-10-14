import React from 'react';
import styled from 'styled-components';
import { Menu, MenuProps } from 'antd';

const StyledMenu = styled(Menu)`
  &.ant-menu {
    background-color: transparent;
    border-right: 0;
    /* KDAPT Option-A: sidebar-scoped tokens. The menu lives inside the
       teal-tinted sidebar; selected items now get a saturated teal accent
       (white text on dark teal) so the active route is unmissable. */
    color: var(--sidebar-text);

    &:not(.ant-menu-horizontal) {
      .ant-menu-item-selected {
        color: var(--sidebar-selected-text);
        background-color: var(--sidebar-selected-bg);
      }
    }

    .ant-menu-item-group {
      margin-top: 20px;

      &:first-child {
        margin-top: 0;
      }
    }

    .ant-menu-item-group-title {
      font-size: 12px;
      font-weight: 700;
      padding: 5px 16px;
      color: var(--sidebar-section-header);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }

    .ant-menu-item {
      line-height: 28px;
      height: auto;
      margin: 0;
      font-weight: 500;

      &:not(last-child) {
        margin-bottom: 0;
      }

      &:not(.ant-menu-item-disabled):hover {
        color: inherit;
        background-color: var(--sidebar-hover);
      }

      &:not(.ant-menu-item-disabled):active {
        background-color: var(--sidebar-active-bg);
      }

      &:active {
        background-color: transparent;
      }

      &-selected {
        color: var(--sidebar-selected-text);

        &:after {
          display: none;
        }

        &:hover {
          color: var(--sidebar-selected-text);
          background-color: var(--sidebar-selected-bg);
        }
      }
    }
  }
`;

export default function SidebarMenu({
  items,
  selectedKeys,
  onSelect,
}: MenuProps) {
  return (
    <StyledMenu
      mode="inline"
      items={items}
      selectedKeys={selectedKeys}
      onSelect={onSelect}
    />
  );
}
