import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useFieldArray, useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { ArrowLeft, Plus, Trash2, Save } from 'lucide-react';
import { FamilyLayout } from '../components/layout/FamilyLayout';
import { SkeletonCard } from '../components/common/SkeletonCard';
import { ElderLinkManager } from '../components/forms/ElderLinkManager';
import {
  useCreateElder,
  useElderProfile,
  useGenerateElderLink,
  useRevokeElderLink,
  useUpdateElder,
} from '../features/elders/useElders';
import { useToast } from '../contexts/ToastContext';
import { elderProfileFormSchema, type ElderProfileFormValues } from '../schemas/elderProfileSchema';
import type { ElderLinkResponse } from '../types';
import { splitCsvTags } from '../utils/formatters';

export const ElderProfilePage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const isNew = !id || id === 'new';
  const navigate = useNavigate();
  const { notify } = useToast();

  const profileQ = useElderProfile(isNew ? undefined : id);
  const createMutation = useCreateElder();
  const updateMutation = useUpdateElder(isNew ? '' : id!);
  const generateLinkMutation = useGenerateElderLink(isNew ? '' : id!);
  const revokeLinkMutation = useRevokeElderLink(isNew ? '' : id!);
  const [generatedLink, setGeneratedLink] = useState<ElderLinkResponse | null>(null);

  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ElderProfileFormValues>({
    resolver: zodResolver(elderProfileFormSchema),
    defaultValues: {
      name: '',
      age: 72,
      language: 'hi-IN',
      city: 'Delhi',
      timezone: 'Asia/Kolkata',
      conditionsText: '',
      allergiesText: '',
      medicines: [{ name: '', dose: '', time: '08:00', purpose: '' }],
      contacts: [{ name: '', relation: 'son', email: '', phone: '', priority: 1, role: 'family' }],
      checkinTimesText: '09:00',
      festive_mode: false,
      consentGiven: true,
      consentGivenBy: '',
    },
  });

  const medFields = useFieldArray({ control, name: 'medicines' });
  const contactFields = useFieldArray({ control, name: 'contacts' });

  useEffect(() => {
    const elder = profileQ.data;
    if (!elder) return;
    reset({
      name: elder.name,
      age: elder.age,
      language: elder.language,
      city: elder.city,
      timezone: elder.timezone,
      conditionsText: elder.conditions.join(', '),
      allergiesText: elder.allergies.join(', '),
      medicines:
        elder.medicines.length > 0
          ? elder.medicines
          : [{ name: '', dose: '', time: '08:00', purpose: '' }],
      contacts: elder.contacts,
      checkinTimesText: elder.checkin_times.join(', '),
      festive_mode: elder.festive_mode,
      consentGiven: true,
      consentGivenBy: elder.consent.given_by,
    });
  }, [profileQ.data, reset]);

  const onSubmit = async (values: ElderProfileFormValues) => {
    const payload = {
      name: values.name,
      age: values.age,
      language: values.language,
      city: values.city,
      timezone: values.timezone,
      conditions: splitCsvTags(values.conditionsText),
      allergies: splitCsvTags(values.allergiesText),
      medicines: values.medicines.filter((m) => m.name.trim()),
      contacts: values.contacts,
      checkin_times: splitCsvTags(values.checkinTimesText),
      festive_mode: values.festive_mode,
      consent: {
        given: values.consentGiven,
        given_by: values.consentGivenBy,
        given_at: profileQ.data?.consent.given_at || new Date().toISOString(),
        scope: 'daily_voice_wellbeing_checkin_and_family_alerts',
      },
    };

    try {
      if (isNew) {
        const created = await createMutation.mutateAsync(payload);
        notify(`Created profile for ${created.name}. Now generate an elder link.`, 'success');
        navigate(`/family/elder/${created.elder_id}/profile`, { replace: true });
      } else {
        await updateMutation.mutateAsync(payload);
        notify('Elder profile saved.', 'success');
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to save elder profile.', 'error');
    }
  };

  const handleGenerateLink = async () => {
    try {
      const link = await generateLinkMutation.mutateAsync();
      setGeneratedLink(link);
      notify('New elder access link generated.', 'success');
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to generate link.', 'error');
    }
  };

  const handleRevokeLink = async () => {
    try {
      await revokeLinkMutation.mutateAsync();
      setGeneratedLink(null);
      notify('Elder access link revoked.', 'info');
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to revoke link.', 'error');
    }
  };

  if (!isNew && profileQ.isLoading) {
    return (
      <FamilyLayout>
        <SkeletonCard lines={6} />
      </FamilyLayout>
    );
  }

  return (
    <FamilyLayout>
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <Link
              to={isNew ? '/family' : `/family/elder/${id}`}
              className="inline-flex items-center gap-1 text-xs font-semibold text-winter-teal hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              {isNew ? 'Back to Family Home' : 'Back to Elder Dashboard'}
            </Link>
            <h1 className="mt-1 text-2xl font-bold text-winter-navy">
              {isNew ? 'Onboard Elder Profile' : `Manage ${profileQ.data?.name || 'Elder'} Profile`}
            </h1>
          </div>
        </div>

        {/* Elder Link Manager (visible once elder exists) */}
        {!isNew && profileQ.data && (
          <ElderLinkManager
            elderName={profileQ.data.name}
            hasActiveLink={Boolean(profileQ.data.has_active_elder_link)}
            tokenExpiresAt={profileQ.data.token_expires_at}
            timezone={profileQ.data.timezone}
            generatedLink={generatedLink}
            isGenerating={generateLinkMutation.isPending}
            isRevoking={revokeLinkMutation.isPending}
            onGenerate={() => void handleGenerateLink()}
            onRevoke={() => void handleRevokeLink()}
          />
        )}

        <form
          onSubmit={handleSubmit(onSubmit)}
          className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
          noValidate
        >
          {/* Basic Details */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="elder-name" className="block text-xs font-semibold text-winter-navy">
                Full Name *
              </label>
              <input
                id="elder-name"
                {...register('name')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                placeholder="e.g. Meera Verma"
              />
              {errors.name && <p className="mt-1 text-xs text-red-700">{errors.name.message}</p>}
            </div>

            <div>
              <label htmlFor="elder-age" className="block text-xs font-semibold text-winter-navy">
                Age *
              </label>
              <input
                id="elder-age"
                type="number"
                {...register('age', { valueAsNumber: true })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.age && <p className="mt-1 text-xs text-red-700">{errors.age.message}</p>}
            </div>

            <div>
              <label
                htmlFor="elder-language"
                className="block text-xs font-semibold text-winter-navy"
              >
                Preferred Spoken Language *
              </label>
              <select
                id="elder-language"
                {...register('language')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="hi-IN">Hindi (hi-IN)</option>
                <option value="en-IN">Indian English (en-IN)</option>
              </select>
            </div>

            <div>
              <label htmlFor="elder-city" className="block text-xs font-semibold text-winter-navy">
                City (for Winter Weather & AQI) *
              </label>
              <input
                id="elder-city"
                {...register('city')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                placeholder="Delhi"
              />
              {errors.city && <p className="mt-1 text-xs text-red-700">{errors.city.message}</p>}
            </div>

            <div>
              <label
                htmlFor="elder-timezone"
                className="block text-xs font-semibold text-winter-navy"
              >
                Timezone
              </label>
              <input
                id="elder-timezone"
                {...register('timezone')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                placeholder="Asia/Kolkata"
              />
            </div>

            <div>
              <label htmlFor="elder-times" className="block text-xs font-semibold text-winter-navy">
                Check-In Times (comma-separated HH:MM) *
              </label>
              <input
                id="elder-times"
                {...register('checkinTimesText')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                placeholder="09:00, 19:30"
              />
              {errors.checkinTimesText && (
                <p className="mt-1 text-xs text-red-700">{errors.checkinTimesText.message}</p>
              )}
            </div>
          </div>

          {/* Conditions & Allergies */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="elder-conditions"
                className="block text-xs font-semibold text-winter-navy"
              >
                Medical Conditions (comma-separated)
              </label>
              <input
                id="elder-conditions"
                {...register('conditionsText')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                placeholder="hypertension, mild COPD"
              />
            </div>
            <div>
              <label
                htmlFor="elder-allergies"
                className="block text-xs font-semibold text-winter-navy"
              >
                Allergies (comma-separated)
              </label>
              <input
                id="elder-allergies"
                {...register('allergiesText')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                placeholder="penicillin"
              />
            </div>
          </div>

          {/* Medicines */}
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-winter-navy">Medicines</h2>
              <button
                type="button"
                onClick={() => medFields.append({ name: '', dose: '', time: '08:00', purpose: '' })}
                className="inline-flex items-center gap-1 rounded-lg bg-winter-mist px-2.5 py-1 text-xs font-semibold text-winter-navy hover:bg-slate-200"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Medicine
              </button>
            </div>
            <div className="mt-3 space-y-3">
              {medFields.fields.map((field, index) => (
                <div
                  key={field.id}
                  className="grid grid-cols-1 gap-2 rounded-xl border border-slate-200 bg-winter-cream/50 p-3 sm:grid-cols-4"
                >
                  <input
                    {...register(`medicines.${index}.name`)}
                    placeholder="Name (e.g. amlodipine)"
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                  <input
                    {...register(`medicines.${index}.dose`)}
                    placeholder="Dose (e.g. 5 mg)"
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                  <input
                    {...register(`medicines.${index}.time`)}
                    placeholder="Time (08:00 / as needed)"
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                  <div className="flex items-center gap-1.5">
                    <input
                      {...register(`medicines.${index}.purpose`)}
                      placeholder="Purpose (blood pressure)"
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    />
                    <button
                      type="button"
                      aria-label="Remove medicine"
                      onClick={() => medFields.remove(index)}
                      className="rounded-lg p-1.5 text-red-700 hover:bg-red-50"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Emergency Contacts */}
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-winter-navy">Emergency Contacts *</h2>
              <button
                type="button"
                onClick={() =>
                  contactFields.append({
                    name: '',
                    relation: '',
                    email: '',
                    phone: '',
                    priority: contactFields.fields.length + 1,
                    role: 'volunteer',
                  })
                }
                className="inline-flex items-center gap-1 rounded-lg bg-winter-mist px-2.5 py-1 text-xs font-semibold text-winter-navy hover:bg-slate-200"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Contact
              </button>
            </div>
            {errors.contacts?.message && (
              <p className="mt-1 text-xs text-red-700">{errors.contacts.message}</p>
            )}
            <div className="mt-3 space-y-3">
              {contactFields.fields.map((field, index) => (
                <div
                  key={field.id}
                  className="grid grid-cols-1 gap-2 rounded-xl border border-slate-200 bg-winter-cream/50 p-3 sm:grid-cols-6"
                >
                  <input
                    {...register(`contacts.${index}.name`)}
                    placeholder="Name"
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                  <input
                    {...register(`contacts.${index}.relation`)}
                    placeholder="Relation"
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                  <input
                    {...register(`contacts.${index}.email`)}
                    placeholder="Email"
                    type="email"
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                  <input
                    {...register(`contacts.${index}.phone`)}
                    placeholder="Phone"
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                  <select
                    {...register(`contacts.${index}.role`)}
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="family">Family</option>
                    <option value="volunteer">Volunteer / ASHA</option>
                  </select>
                  <div className="flex items-center gap-1.5">
                    <input
                      type="number"
                      min={1}
                      max={10}
                      {...register(`contacts.${index}.priority`, { valueAsNumber: true })}
                      aria-label="Contact priority"
                      className="w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
                    />
                    {contactFields.fields.length > 1 && (
                      <button
                        type="button"
                        aria-label="Remove contact"
                        onClick={() => contactFields.remove(index)}
                        className="rounded-lg p-1.5 text-red-700 hover:bg-red-50"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Festive Travel Mode + Consent */}
          <div className="space-y-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <label className="flex items-start gap-3 text-sm">
              <input
                type="checkbox"
                {...register('festive_mode')}
                className="mt-1 h-4 w-4 rounded"
              />
              <span>
                <strong className="text-winter-navy">Enable Festive Travel Mode</strong>
                <span className="block text-xs text-winter-slate">
                  Schedules 3 daily check-in windows (09:00, 14:00, 19:30 in elder&apos;s timezone)
                  while family travels.
                </span>
              </span>
            </label>

            <div className="border-t border-slate-200 pt-3">
              <label className="flex items-start gap-3 text-sm">
                <input
                  id="consent-checkbox"
                  type="checkbox"
                  {...register('consentGiven')}
                  className="mt-1 h-4 w-4 rounded"
                />
                <span>
                  <strong className="text-winter-navy">Elder Wellbeing Check-In Consent *</strong>
                  <span className="block text-xs text-winter-slate">
                    I confirm the elder agrees to daily Winter Saathi voice check-ins and family
                    wellbeing notifications.
                  </span>
                </span>
              </label>
              {errors.consentGiven && (
                <p className="mt-1 text-xs font-medium text-red-700">
                  {errors.consentGiven.message}
                </p>
              )}

              <div className="mt-3">
                <label
                  htmlFor="consent-by"
                  className="block text-xs font-semibold text-winter-navy"
                >
                  Consent Recorded By *
                </label>
                <input
                  id="consent-by"
                  {...register('consentGivenBy')}
                  placeholder="e.g. Meera Verma (recorded by Priya)"
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                />
                {errors.consentGivenBy && (
                  <p className="mt-1 text-xs text-red-700">{errors.consentGivenBy.message}</p>
                )}
              </div>
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-2 rounded-xl bg-winter-navy px-6 py-2.5 text-sm font-semibold text-white hover:bg-winter-slate disabled:opacity-60"
            >
              <Save className="h-4 w-4" />
              {isSubmitting ? 'Saving...' : isNew ? 'Create Elder Profile' : 'Save Changes'}
            </button>
          </div>
        </form>
      </div>
    </FamilyLayout>
  );
};
