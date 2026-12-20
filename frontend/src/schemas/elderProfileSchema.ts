import { z } from 'zod';

export const medicineSchema = z.object({
  med_id: z.string().optional(),
  name: z.string().trim().min(1, 'Medicine name is required').max(120),
  dose: z.string().trim().min(1, 'Dose is required').max(80),
  time: z.string().trim().min(1, 'Schedule time is required').max(40),
  purpose: z.string().trim().min(1, 'Purpose is required').max(160),
});

export const contactSchema = z.object({
  name: z.string().trim().min(1, 'Contact name is required').max(100),
  relation: z.string().trim().min(1, 'Relation is required').max(60),
  email: z.string().trim().email('Enter a valid email address'),
  phone: z.string().trim().max(30),
  priority: z.number().int().min(1).max(10),
  role: z.enum(['family', 'volunteer']),
});

export const elderProfileFormSchema = z.object({
  name: z.string().trim().min(2, 'Full name is required').max(120),
  age: z.number().int().min(50, 'Age must be at least 50').max(120, 'Enter a valid age'),
  language: z.enum(['hi-IN', 'en-IN']),
  city: z.string().trim().min(2, 'City is required for winter weather context').max(100),
  timezone: z.string().trim().min(2).max(64),
  conditionsText: z.string(),
  allergiesText: z.string(),
  medicines: z.array(medicineSchema).max(30),
  contacts: z.array(contactSchema).min(1, 'At least one emergency contact is required').max(10),
  checkinTimesText: z
    .string()
    .trim()
    .min(4, 'Provide at least one HH:MM check-in time')
    .refine(
      (val) =>
        val
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean)
          .every((t) => /^([01]\d|2[0-3]):[0-5]\d$/.test(t)),
      'Use comma-separated 24-hour times such as 09:00, 19:30'
    ),
  festive_mode: z.boolean(),
  consentGiven: z.literal(true, {
    errorMap: () => ({ message: 'Elder consent must be confirmed before saving.' }),
  }),
  consentGivenBy: z.string().trim().min(2, 'Specify who recorded consent').max(120),
});

export type ElderProfileFormValues = z.infer<typeof elderProfileFormSchema>;

export const loginFormSchema = z.object({
  email: z.string().trim().email('Enter a valid email address'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
});

export type LoginFormValues = z.infer<typeof loginFormSchema>;

export const signupFormSchema = z
  .object({
    name: z.string().trim().min(2, 'Full name must be at least 2 characters').max(100),
    email: z.string().trim().email('Enter a valid email address'),
    password: z.string().min(6, 'Password must be at least 6 characters').max(128),
    confirmPassword: z.string().min(6, 'Please confirm your password'),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Passwords do not match',
    path: ['confirmPassword'],
  });

export type SignupFormValues = z.infer<typeof signupFormSchema>;
