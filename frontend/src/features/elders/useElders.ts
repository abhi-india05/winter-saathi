import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../services/api/apiClient';

export function useEldersList() {
  return useQuery({
    queryKey: ['elders'],
    queryFn: async () => (await apiClient.listElders()).elders,
  });
}

export function useElderProfile(elderId: string | undefined) {
  return useQuery({
    queryKey: ['elder', elderId],
    queryFn: () => apiClient.getElder(elderId!),
    enabled: Boolean(elderId && elderId !== 'new'),
  });
}

export function useCreateElder() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Record<string, unknown>) => apiClient.createElder(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['elders'] });
    },
  });
}

export function useUpdateElder(elderId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Record<string, unknown>) => apiClient.updateElder(elderId, payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['elders'] });
      void qc.invalidateQueries({ queryKey: ['elder', elderId] });
      void qc.invalidateQueries({ queryKey: ['trends', elderId] });
    },
  });
}

export function useGenerateElderLink(elderId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiClient.generateElderLink(elderId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['elder', elderId] });
    },
  });
}

export function useRevokeElderLink(elderId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiClient.revokeElderLink(elderId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['elder', elderId] });
    },
  });
}
