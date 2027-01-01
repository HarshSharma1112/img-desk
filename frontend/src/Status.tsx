export function Status({ ready, failed }: { ready: boolean; failed: boolean }) {
  return (
    <p role="status">
      {failed
        ? "Services unavailable"
        : ready
          ? "Services ready"
          : "Checking services…"}
    </p>
  );
}
