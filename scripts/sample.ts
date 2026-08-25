export const KUBOTA_URL = "https://www.cpsc.gov/Recalls/2025/Kubota-Tractor-Corporation-Recalls-RTV-Series-Utility-Vehicles-Due-to-Crash-Hazard";
export const KUBOTA_PRODUCT = JSON.stringify({
  brand: "Kubota",
  extra_id: "",
  manufacture_date: "",
  model: "RTV520",
  serial_or_lot: "12000",
});

export function assertSampleReadback(caseValue: any, attempt: any): void {
  if (caseValue?.state !== "QUARANTINED") throw new Error("sample case did not reach QUARANTINED");
  if (attempt?.verdict !== "AFFECTED") throw new Error("sample attempt did not derive AFFECTED");
  if (caseValue.latest_attempt_id !== attempt.attempt_id) throw new Error("sample attempt binding is inconsistent");
  if (attempt.expected_recall_number !== "25-249" || attempt.source_url !== KUBOTA_URL) {
    throw new Error("sample official notice binding is inconsistent");
  }
}

