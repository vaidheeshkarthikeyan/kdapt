import { SETTINGS } from '@/utils/enum';
import DatabaseOutlined from '@ant-design/icons/DatabaseOutlined';
import ProjectOutlined from '@ant-design/icons/ProjectOutlined';
import FileTextOutlined from '@ant-design/icons/FileTextOutlined';
import BgColorsOutlined from '@ant-design/icons/BgColorsOutlined';
import AppstoreOutlined from '@ant-design/icons/AppstoreOutlined';
import TeamOutlined from '@ant-design/icons/TeamOutlined';
import SaveOutlined from '@ant-design/icons/SaveOutlined';

export const getSettingMenu = (menu: SETTINGS) =>
  ({
    [SETTINGS.DATA_SOURCE]: {
      icon: DatabaseOutlined,
      label: 'Data source settings',
    },
    [SETTINGS.MODELS]: {
      icon: AppstoreOutlined,
      label: 'Models',
    },
    [SETTINGS.SAVED_MODELS]: {
      icon: SaveOutlined,
      label: 'Saved Models',
    },
    [SETTINGS.PROJECT]: {
      icon: ProjectOutlined,
      label: 'Project settings',
    },
    [SETTINGS.REPORT_TEMPLATES]: {
      icon: FileTextOutlined,
      label: 'Dash Report templates',
    },
    [SETTINGS.USERS_AND_ROLES]: {
      icon: TeamOutlined,
      label: 'Users & Roles',
    },
    [SETTINGS.APPEARANCE]: {
      icon: BgColorsOutlined,
      label: 'Appearance',
    },
  })[menu] || null;
