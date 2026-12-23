/** Days as people write them. */

/** Write a day such as 2027-01-01 as "1 January", in every time zone. */
export function dayAndMonth(day: string): string {
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  });
}
