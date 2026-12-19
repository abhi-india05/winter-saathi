import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../services/api/apiClient';

export function useElderAlerts(elderId: string | undefined) {
  return useQuery({
    queryKey: ['alerts', elderId],
    queryFn: async () => (await apiClient.getAlerts(elderId!)).alerts,
    enabled: Boolean(elderId),
  });
}

export function useAcknowledgeAlert(elderId: string | undefined) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (alertId: string) => apiClient.acknowledgeAlert(alertId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['alerts', elderId] });
      void qc.invalidateQueries({ queryKey: ['elders'] });
    },
  });
}
