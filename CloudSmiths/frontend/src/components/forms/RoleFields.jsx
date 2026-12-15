import { BloodGroupPicker, Field } from '../ui.jsx';
import LocationPicker from '../LocationPicker.jsx';

/** Which values each account type sends to the API (keeps payloads clean). */
export const ROLE_KEYS = {
  donor: ['name', 'contact', 'age', 'blood_group', 'last_donation_month', 'latitude', 'longitude'],
  receiver: ['name', 'contact', 'hospital_name', 'blood_group', 'latitude', 'longitude'],
  hospital: ['name', 'contact', 'address', 'facility_type', 'latitude', 'longitude'],
};

/** Shared helper: builds `{ [name]: value }` patches for controlled inputs. */
function bind(values, onChange) {
  return (name) => ({
    id: name,
    name,
    value: values[name] ?? '',
    onChange: (event) => onChange({ [name]: event.target.value }),
  });
}

function LocationField({ values, onChange, errors }) {
  return (
    <div className="field">
      <span className="field-label">Location on the map</span>
      <LocationPicker
        value={{ latitude: values.latitude, longitude: values.longitude }}
        onChange={(latitude, longitude) => onChange({ latitude, longitude })}
        error={errors.latitude || errors.longitude}
      />
    </div>
  );
}

function DonorFields({ values, onChange, errors }) {
  const b = bind(values, onChange);
  return (
    <>
      <div className="form-grid">
        <Field id="name" label="Full name" error={errors.name}>
          <input className="input" type="text" autoComplete="name" maxLength={100} required {...b('name')} />
        </Field>
        <Field id="contact" label="Contact number" error={errors.contact}
          hint="Shared with a receiver only after you accept their request.">
          <input className="input" type="tel" autoComplete="tel" placeholder="+91 98765 43210" required {...b('contact')} />
        </Field>
        <Field id="age" label="Age" error={errors.age} hint="Donors must be between 18 and 65.">
          <input className="input" type="number" min={18} max={65} required {...b('age')} />
        </Field>
        <Field id="last_donation_month" label="Last donation (optional)" error={errors.last_donation_month}
          hint="Month and year of your most recent donation.">
          <input className="input" type="month" {...b('last_donation_month')} />
        </Field>
      </div>
      <Field label="Your blood group" error={errors.blood_group}>
        <BloodGroupPicker value={values.blood_group || null} onChange={(group) => onChange({ blood_group: group })} />
      </Field>
      <LocationField values={values} onChange={onChange} errors={errors} />
    </>
  );
}

function ReceiverFields({ values, onChange, errors }) {
  const b = bind(values, onChange);
  return (
    <>
      <div className="form-grid">
        <Field id="name" label="Your name" error={errors.name}>
          <input className="input" type="text" autoComplete="name" maxLength={100} required {...b('name')} />
        </Field>
        <Field id="contact" label="Contact number" error={errors.contact}>
          <input className="input" type="tel" autoComplete="tel" placeholder="+91 98765 43210" required {...b('contact')} />
        </Field>
        <Field id="hospital_name" label="Hospital / clinic" error={errors.hospital_name}>
          <input className="input" type="text" maxLength={150} required {...b('hospital_name')} />
        </Field>
      </div>
      <Field label="Usual blood group (optional)" error={errors.blood_group}
        hint="Optional. Helps us pre-filter the donor list; you choose the group for each request.">
        <BloodGroupPicker value={values.blood_group || null} onChange={(group) => onChange({ blood_group: group })} />
      </Field>
      <LocationField values={values} onChange={onChange} errors={errors} />
    </>
  );
}

function HospitalFields({ values, onChange, errors, showHospitalId }) {
  const b = bind(values, onChange);
  return (
    <>
      <div className="form-grid">
        {showHospitalId && (
          <Field id="hospital_id" label="Hospital ID" error={errors.hospital_id}
            hint="Your registration or licence number (3–20 letters, digits or hyphens).">
            <input className="input" type="text" placeholder="e.g. HOSP-001" required {...b('hospital_id')} />
          </Field>
        )}
        <Field id="name" label="Hospital / blood bank name" error={errors.name}>
          <input className="input" type="text" maxLength={150} required {...b('name')} />
        </Field>
        <Field id="contact" label="Contact number" error={errors.contact}>
          <input className="input" type="tel" autoComplete="tel" placeholder="0866 2222222" required {...b('contact')} />
        </Field>
        <Field id="facility_type" label="Type" error={errors.facility_type}>
          <select className="input" {...b('facility_type')}>
            <option value="hospital">Hospital</option>
            <option value="blood_bank">Blood bank</option>
          </select>
        </Field>
      </div>
      <Field id="address" label="Address" error={errors.address}
        hint="Shown to receivers looking for nearby help.">
        <input className="input" type="text" autoComplete="street-address" maxLength={255} required {...b('address')} />
      </Field>
      <LocationField values={values} onChange={onChange} errors={errors} />
    </>
  );
}

export default function RoleFields({ role, values, onChange, errors = {}, showHospitalId = false }) {
  if (role === 'donor') return <DonorFields values={values} onChange={onChange} errors={errors} />;
  if (role === 'receiver') return <ReceiverFields values={values} onChange={onChange} errors={errors} />;
  return <HospitalFields values={values} onChange={onChange} errors={errors} showHospitalId={showHospitalId} />;
}
