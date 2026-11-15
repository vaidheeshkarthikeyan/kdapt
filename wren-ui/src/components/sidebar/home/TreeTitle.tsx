import { useState } from 'react';
import styled from 'styled-components';
import { Dropdown } from 'antd';
import type { MenuProps } from 'antd';
import EditOutlined from '@ant-design/icons/EditOutlined';
import MoreOutlined from '@ant-design/icons/MoreOutlined';
import SettingOutlined from '@ant-design/icons/SettingOutlined';
import LabelTitle from '@/components/sidebar/LabelTitle';
import TreeTitleInput from '@/components/sidebar/home/TreeTitleInput';
import { DeleteThreadModal } from '@/components/modals/DeleteModal';

const MENU_ITEM_KEYS = {
  RENAME: 'rename',
  REFRESH: 'refresh',
  SETTINGS: 'settings',
  DELETE: 'delete',
};

const StyledDropdownWrapper = styled.div`
  a:hover {
    color: white;
  }
`;

interface TreeTitleProps {
  id: string;
  title: string;
  onDelete?: (id: string) => void;
  onRename?: (id: string, newName: string) => void;
  onRefresh?: (id: string) => void;
  onOpenThreadSettings?: (id: string) => void;
  canManage?: boolean;
  canEdit?: boolean;
}

export default function TreeTitle(props: TreeTitleProps) {
  const { id, onDelete, onRename, canManage = true, canEdit = true } = props;
  const [title, setTitle] = useState(props.title);
  const [isEditing, setIsEditing] = useState(false);

  const onCancelChange = () => {
    setIsEditing(false);
    setTitle(props.title);
  };

  const onChangeTitle = (newThreadTitle: string) => {
    setIsEditing(false);
    setTitle(newThreadTitle);
    onRename && onRename(id, newThreadTitle);
  };

  const onDeleteData = (id: string) => {
    onDelete && onDelete(id);
  };

  const allMenuItems: (NonNullable<MenuProps['items']>[number] & {
    allowed: boolean;
  })[] = [
    {
      allowed: canManage,
      label: (
        <>
          <EditOutlined className="mr-2" />
          Rename
        </>
      ),
      key: MENU_ITEM_KEYS.RENAME,
      onClick: ({ domEvent }) => {
        domEvent.stopPropagation();
        setIsEditing(true);
      },
    },
    {
      allowed: canEdit,
      label: <>Refresh cache</>,
      key: MENU_ITEM_KEYS.REFRESH,
      onClick: ({ domEvent }) => {
        domEvent.stopPropagation();
        props.onRefresh && props.onRefresh(id);
      },
    },
    {
      allowed: canEdit,
      label: (
        <>
          <SettingOutlined className="mr-2" />
          Settings
        </>
      ),
      key: MENU_ITEM_KEYS.SETTINGS,
      onClick: ({ domEvent }) => {
        domEvent.stopPropagation();
        props.onOpenThreadSettings && props.onOpenThreadSettings(id);
      },
    },
    {
      allowed: canManage,
      label: <DeleteThreadModal onConfirm={() => onDeleteData(id)} />,
      key: MENU_ITEM_KEYS.DELETE,
      onClick: ({ domEvent }) => {
        domEvent.stopPropagation();
      },
    },
  ];
  const menuItems: MenuProps['items'] = allMenuItems
    .filter((item) => item.allowed)
    // eslint-disable-next-line @typescript-eslint/no-unused-vars
    .map(({ allowed, ...item }) => item as any);

  return isEditing ? (
    <TreeTitleInput
      title={title}
      onCancelChange={onCancelChange}
      onSetTitle={setTitle}
      onRename={onChangeTitle}
    />
  ) : (
    <LabelTitle
      title={title}
      appendIcon={
        menuItems.length > 0 && (
          <Dropdown
            trigger={['click']}
            overlayStyle={{ userSelect: 'none', minWidth: 150 }}
            menu={{ items: menuItems }}
            dropdownRender={(menu) => (
              <StyledDropdownWrapper>{menu}</StyledDropdownWrapper>
            )}
          >
            <MoreOutlined onClick={(event) => event.stopPropagation()} />
          </Dropdown>
        )
      }
    />
  );
}
