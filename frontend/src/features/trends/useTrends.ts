import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../../services/api/apiClient';

export function useElderTrends(elderId: string | undefined) {
  return useQuery({
    queryKey: ['trends', elderId],
    queryFn: () => apiClient.getTrends(elderId!),
    enabled: Boolean(elderId),
  });
}
