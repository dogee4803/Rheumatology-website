export function validateReport(data) {
  const errors = [];
  if (!data || typeof data !== "object") errors.push("empty");
  if (!data.id) errors.push("id");
  if (!data.analysisId) errors.push("analysisId");
  if (!data.version) errors.push("version");
  if (
    !data.class ||
    !(
      data.class.code in
      { inflammation: 1, erosion: 1, none: 1, unavailable: 1 }
    )
  )
    errors.push("class.code");

  if (
    data.class &&
    data.class.code !== "none" &&
    data.class.code !== "unavailable"
  ) {
    if (!Array.isArray(data.findings) || !data.findings.length)
      errors.push("findings.required");
    else {
      data.findings.forEach((f, i) => {
        if (!f.type || !(f.type in { inflammation: 1, erosion: 1 }))
          errors.push(`findings[${i}].type`);
        if (
          !f.sliceRef ||
          typeof f.sliceRef.series !== "number" ||
          typeof f.sliceRef.frame !== "number"
        )
          errors.push(`findings[${i}].sliceRef`);
      });
    }
  }

  if (errors.length) {
    const e = new Error("SCHEMA_VIOLATION");
    e.details = errors;
    throw e;
  }
  return data;
}
