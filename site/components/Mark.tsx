/** A voice waveform with one bar wrong: what Tuner looks for. */
export function Mark() {
  return (
    <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24">
      <path stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" d="M3 9v6M9 4v16M21 8v8" />
      <path stroke="var(--color-wrong)" strokeWidth="3.5" strokeLinecap="round" d="M15 7v10" />
    </svg>
  );
}
