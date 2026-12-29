// The written content a reviewer read, sent with a review request (audit R-912, B3): invented texts only.
export const readContent = (effect = "Effect.", cause = "Cause.", managementQuestion = "predictability") => ({
  managementQuestion,
  effect: { text: effect, lang: "en" },
  cause: { text: cause, lang: "en" },
});
