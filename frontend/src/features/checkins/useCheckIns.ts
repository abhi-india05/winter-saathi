import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../../services/api/apiClient';

export function useElderCheckIns(elderId: string | undefined, days = 14) {
  return useQuery({
    queryKey: ['checkins', elderId, days],
    queryFn: async () => (await apiClient.getCheckIns(elderId!, days)).checkins,
    enabled: Boolean(elderId),
  });
}
