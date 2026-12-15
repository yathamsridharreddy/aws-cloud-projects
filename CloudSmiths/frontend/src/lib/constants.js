export const BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];

export const ROLES = {
  donor: { label: 'Donor', title: 'Blood donor', dashboard: '/dashboard/donor' },
  receiver: { label: 'Receiver', title: 'Blood receiver', dashboard: '/dashboard/receiver' },
  hospital: { label: 'Hospital', title: 'Hospital / blood bank', dashboard: '/dashboard/hospital' },
};

export const ROLE_ORDER = ['donor', 'receiver', 'hospital'];

export const DEFAULT_CENTER = [20.5937, 78.9629]; // centre of India
