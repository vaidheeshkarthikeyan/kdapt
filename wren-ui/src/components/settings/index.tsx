import { useEffect, useMemo, useState } from 'react';
import { Modal, Layout, Button } from 'antd';
import styled from 'styled-components';
import { SETTINGS } from '@/utils/enum';
import { makeIterable } from '@/utils/iteration';
import { ModalAction } from '@/hooks/useModalAction';
import SettingOutlined from '@ant-design/icons/SettingOutlined';
import InfoCircleOutlined from '@ant-design/icons/InfoCircleOutlined';
import dynamic from 'next/dynamic';
import DataSourceSettings from './DataSourceSettings';
import ProjectSettings from './ProjectSettings';
import AppearanceSettings from './AppearanceSettings';
import ModelsSettings from './ModelsSettings';
import SavedModelsSettings from './SavedModelsSettings';
import UsersAndRolesSettings from './UsersAndRolesSettings';
import { getSettingMenu } from './utils';
import { AccessPermission, useAccess } from '@/contexts/ModelSetContext';

// Panels shown only to users holding this permission on the active ModelSet.
const MENU_PERMISSIONS: Partial<Record<SETTINGS, AccessPermission>> = {
  [SETTINGS.DATA_SOURCE]: 'admin',
  [SETTINGS.MODELS]: 'admin',
  [SETTINGS.USERS_AND_ROLES]: 'admin',
  [SETTINGS.SAVED_MODELS]: 'model',
  [SETTINGS.PROJECT]: 'model',
  [SETTINGS.REPORT_TEMPLATES]: 'analyze',
};

// Dynamic import prevents ReportTemplatesSettings (and its report/builder deps)
// from being evaluated during SSR or bundled into the settings-modal entry chunk.
const ReportTemplatesSettings = dynamic(
  () => import('./ReportTemplatesSettings'),
  { ssr: false },
);
import {
  useGetSettingsLazyQuery,
  GetSettingsQuery,
} from '@/apollo/client/graphql/settings.generated';

const { Sider, Content } = Layout;

type Props = ModalAction<any, any> & {
  loading?: boolean;
};

const StyledSider = styled(Sider)`
  .ant-layout-sider-children {
    display: flex;
    flex-direction: column;
    height: 100%;
  }
`;

const StyledModal = styled(Modal)`
  .ant-modal-content {
    overflow: hidden;
  }
  .ant-modal-close-x {
    width: 48px;
    height: 48px;
    line-height: 48px;
  }
`;

const StyledButton = styled(Button)`
  display: flex;
  align-items: center;
  padding: 12px 8px;
  margin-bottom: 4px;
`;

const DynamicComponent = ({
  menu,
  data,
  refetch,
  closeModal,
}: {
  menu: SETTINGS;
  data?: GetSettingsQuery['settings'];
  refetch: () => void;
  closeModal: () => void;
}) => {
  const { dataSource, language } = data || {};
  return (
    {
      [SETTINGS.DATA_SOURCE]: (
        <DataSourceSettings
          type={dataSource?.type}
          sampleDataset={dataSource?.sampleDataset}
          properties={dataSource?.properties}
          refetchSettings={refetch}
          closeModal={closeModal}
        />
      ),
      [SETTINGS.MODELS]: <ModelsSettings />,
      [SETTINGS.SAVED_MODELS]: <SavedModelsSettings />,
      [SETTINGS.PROJECT]: <ProjectSettings data={{ language }} />,
      [SETTINGS.REPORT_TEMPLATES]: <ReportTemplatesSettings />,
      [SETTINGS.USERS_AND_ROLES]: <UsersAndRolesSettings />,
      [SETTINGS.APPEARANCE]: <AppearanceSettings />,
    }[menu] || null
  );
};

const MenuTemplate = ({ currentMenu, value, onClick }) => {
  const current = getSettingMenu(value);
  return (
    <StyledButton
      className={currentMenu === value ? 'geekblue-6 bg-gray-4' : 'gray-8'}
      type="text"
      block
      onClick={() => onClick({ value })}
      icon={<current.icon />}
    >
      {current.label}
    </StyledButton>
  );
};

const MenuIterator = makeIterable(MenuTemplate);

export default function Settings(props: Props) {
  const { onClose, visible } = props;
  const { can } = useAccess();
  const menuList = Object.keys(SETTINGS)
    .map((key) => ({ key, value: SETTINGS[key] as SETTINGS }))
    .filter(({ value }) => {
      const needed = MENU_PERMISSIONS[value];
      return !needed || can(needed);
    });
  const [menu, setMenu] = useState<SETTINGS>(
    menuList[0]?.value ?? SETTINGS.APPEARANCE,
  );
  // Role can change while the modal is mounted (ModelSet switch).
  useEffect(() => {
    if (!menuList.some((m) => m.value === menu)) {
      setMenu(menuList[0]?.value ?? SETTINGS.APPEARANCE);
    }
  }, [menuList.map((m) => m.value).join(), menu]);
  const current = getSettingMenu(menu);
  const [fetchSettings, { data, refetch }] = useGetSettingsLazyQuery({
    fetchPolicy: 'cache-and-network',
  });

  const productVersion = useMemo(() => {
    return data?.settings?.productVersion;
  }, [data?.settings]);

  useEffect(() => {
    if (visible) fetchSettings();
  }, [visible]);

  const onMenuClick = ({ value }) => setMenu(value);

  return (
    <StyledModal
      width={950}
      bodyStyle={{ padding: 0, height: 700 }}
      open={visible}
      footer={null}
      onCancel={onClose}
      destroyOnClose
      centered
    >
      <Layout style={{ height: '100%' }}>
        <StyledSider width={310} className="border-r border-gray-4">
          <div className="gray-9 text-bold py-3 px-5">
            <SettingOutlined className="mr-2" />
            Settings
          </div>
          <div className="p-3 flex-grow-1">
            <MenuIterator
              data={menuList}
              currentMenu={menu}
              onClick={onMenuClick}
            />
          </div>
          {!!productVersion && (
            <div className="gray-7 d-flex align-center p-3 px-5">
              <InfoCircleOutlined className="mr-2 text-sm" />
              Wren AI version: {productVersion}
            </div>
          )}
        </StyledSider>
        <Content className="d-flex flex-column">
          <div className="d-flex align-center gray-9 border-b border-gray-4 text-bold py-3 px-4">
            <current.icon className="mr-2" />
            {current.label}
          </div>
          <div className="flex-grow-1" style={{ overflowY: 'auto' }}>
            <DynamicComponent
              menu={menu}
              data={data?.settings}
              refetch={refetch}
              closeModal={onClose}
            />
          </div>
        </Content>
      </Layout>
    </StyledModal>
  );
}
