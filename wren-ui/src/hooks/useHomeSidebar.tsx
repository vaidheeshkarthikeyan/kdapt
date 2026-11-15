import { useMemo } from 'react';
import { useRouter } from 'next/router';
import { Path } from '@/utils/enum';
import {
  useDeleteThreadMutation,
  useUpdateThreadMutation,
} from '@/apollo/client/graphql/home.generated';
import { gql, useMutation, useQuery } from '@apollo/client';
import { message } from 'antd';
import { THREAD } from '@/apollo/client/graphql/home';

const REFRESH_THREAD_CACHE = gql`
  mutation RefreshThreadCache($threadId: Int!) {
    refreshThreadCache(threadId: $threadId) {
      id
      threadId
    }
  }
`;

export default function useHomeSidebar() {
  const router = useRouter();
  const THREADS_WITH_SETTINGS = gql`
    query ThreadsWithSettings {
      threads {
        id
        summary
        canManage
        canEdit
        settings {
          pinned
          archived
          cacheEnabled
          scheduleFrequency
        }
      }
    }
  `;
  const { data, refetch } = useQuery(THREADS_WITH_SETTINGS, {
    fetchPolicy: 'cache-and-network',
  });
  const [updateThread] = useUpdateThreadMutation({
    onError: (error) => console.error(error),
  });
  const [deleteThread] = useDeleteThreadMutation({
    onError: (error) => console.error(error),
  });
  const [refreshThreadCache] = useMutation(REFRESH_THREAD_CACHE, {
    onError: (error) => console.error(error),
    onCompleted: () => message.success('Refreshing cache. New result added.'),
  });

  const threads = useMemo(() => {
    const items = (data?.threads || []).map((t: any) => {
      const s = t.settings || {};
      let group: 'PINNED' | 'SCHEDULED' | 'DEFAULT' | 'ARCHIVED' = 'DEFAULT';
      if (s.archived) group = 'ARCHIVED';
      else if (s.pinned) group = 'PINNED';
      else if (
        s.cacheEnabled &&
        s.scheduleFrequency &&
        s.scheduleFrequency !== 'NEVER'
      )
        group = 'SCHEDULED';
      return {
        id: t.id.toString(),
        name: t.summary,
        group,
        canManage: t.canManage ?? true,
        canEdit: t.canEdit ?? true,
      };
    });
    return items;
  }, [data]);

  const onSelect = (selectKeys: string[]) => {
    router.push(`${Path.Home}/${selectKeys[0]}`);
  };

  const onRename = async (id: string, newName: string) => {
    await updateThread({
      variables: { where: { id: Number(id) }, data: { summary: newName } },
    });
    refetch();
  };

  const onDelete = async (id) => {
    await deleteThread({ variables: { where: { id: Number(id) } } });
    refetch();
  };

  const onRefresh = async (id: string) => {
    await refreshThreadCache({
      variables: { threadId: Number(id) },
      refetchQueries: [
        {
          query: THREAD,
          variables: { threadId: Number(id) },
        },
      ],
      awaitRefetchQueries: true,
    });
  };

  const onOpenThreadSettings = (id: string) => {
    router.push(`${Path.Home}/${id}?settings=1`);
  };

  return {
    data: { threads },
    onSelect,
    onRename,
    onDelete,
    onRefresh,
    onOpenThreadSettings,
    refetch,
  };
}
