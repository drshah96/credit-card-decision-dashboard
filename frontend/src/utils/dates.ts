/** "2027-01-01" -> "January 1, 2027". Read and written in UTC: a bare ISO day
 * parses as UTC midnight, which is the day before in every US timezone. */
export function formatIsoDay(day: string): string {
  return new Date(day).toLocaleDateString("en-US", { dateStyle: "long", timeZone: "UTC" });
}
