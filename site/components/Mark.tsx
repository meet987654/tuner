/** Three numbers right and one wrong: what Tuner looks for. */
export function Mark() {
  return (
    <svg aria-hidden="true" width="26" height="26" viewBox="0 0 24 24">
      <path fill="currentColor" d="M0 0h11v11H0zM13 0h11v11H13zM0 13h11v11H0z" />
      <rect x="14.25" y="14.25" width="8.5" height="8.5" fill="none" stroke="var(--color-wrong)" strokeWidth="2.5" />
    </svg>
  );
}
