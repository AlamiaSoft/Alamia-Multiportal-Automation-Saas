import type { SemanticActionType } from "../recording/types.js";

export interface ScreenSignals {
  urlPath: string;
  title: string;
  headings: string[];
  hasPasswordInput: boolean;
  hasOtpInput: boolean;
  hasCaptchaWidget: boolean;
  hasPaymentIframe: boolean;
  hasCardInput: boolean;
  hasCalendarWidget: boolean;
}

export interface DetectedMilestone {
  key: string;
  type: SemanticActionType;
  note: string;
  rationale: string;
}

/**
 * Pure, domain-neutral screen milestone detector.
 * Designed for deterministic unit testing against false positives and missed checkpoints.
 */
export function detectMilestonesFromSignals(signals: ScreenSignals): DetectedMilestone[] {
  const results: DetectedMilestone[] = [];
  const contextBlob = `${signals.title} ${signals.headings.join(" | ")} ${signals.urlPath}`.toLowerCase();

  if (
    signals.hasPaymentIframe ||
    signals.hasCardInput ||
    /\b(payment|checkout|pay online|billing)\b/.test(contextBlob)
  ) {
    results.push({
      key: "payment",
      type: "human_checkpoint",
      note: "[AUTO] Payment checkpoint detected",
      rationale: signals.hasPaymentIframe
        ? "payment_iframe_present"
        : signals.hasCardInput
          ? "card_input_present"
          : "payment_context_keyword"
    });
  }

  if (
    signals.hasOtpInput ||
    /\b(one-time|otp|verification code|two-factor|2fa|mfa)\b/.test(contextBlob)
  ) {
    results.push({
      key: "otp",
      type: "human_checkpoint",
      note: "[AUTO] OTP / MFA verification checkpoint detected",
      rationale: signals.hasOtpInput ? "otp_input_present" : "otp_context_keyword"
    });
  }

  if (signals.hasCaptchaWidget) {
    results.push({
      key: "captcha",
      type: "human_checkpoint",
      note: "[AUTO] CAPTCHA / human challenge detected",
      rationale: "captcha_widget_present"
    });
  }

  if (
    signals.hasPasswordInput &&
    /\b(login|log in|sign in|signin|authenticate)\b/.test(contextBlob)
  ) {
    results.push({
      key: "auth",
      type: "annotation",
      note: `[AUTO] Authentication screen detected (${signals.title.slice(0, 60)})`,
      rationale: "password_input_and_auth_context"
    });
  }

  if (
    signals.hasCalendarWidget ||
    /\b(select date|time slot|timeslot|available date|calendar|schedule)\b/.test(contextBlob)
  ) {
    results.push({
      key: "calendar",
      type: "annotation",
      note: `[AUTO] Schedule / calendar selection screen detected (${signals.title.slice(0, 60)})`,
      rationale: signals.hasCalendarWidget ? "calendar_widget_present" : "calendar_context_keyword"
    });
  }

  return results;
}
