import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../../services/api/apiClient';

export function useElderMemories(elderId: string | undefined) {
  return useQuery({
    queryKey: ['memories', elderId],
    queryFn: async () => (await apiClient.getMemories(elderId!)).memories,
    enabled: Boolean(elderId),
  });
}
