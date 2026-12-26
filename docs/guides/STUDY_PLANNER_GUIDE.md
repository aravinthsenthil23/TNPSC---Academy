# TNPSC AI Academy — Study Planner Guide

## 1. Student Learning Onboarding & Profile (`/dashboard/my-learning`)
- **5-Step Wizard:** Target Examination -> Expected/Confirmed Exam Date & Preparation Level -> Daily Capacity & Protected Rest Days -> Optional Adaptive Diagnostic -> Initial Weekly Plan Generation.
- **Exam Date Transparency:** Distinguishes `OFFICIAL_CONFIRMED`, `STUDENT_EXPECTED`, and `OPEN_ENDED` without fabricating official dates.
- **Learning Goals:** Progress is computed deterministically from actual `ExamResult`, `FlashcardReview`, `LearningSession`, `StudentSubjectMetric`, `TopicMastery`, and `ReadingProgress` records.

## 2. Daily, Weekly & Monthly Planner (`/dashboard/study-planner`)
- **Approval Workflow:** Newly generated plans start in `PENDING_APPROVAL` (`PROPOSED` version) and become `ACTIVE` only after explicit student approval (`POST /api/v1/study-plans/{plan_id}/approve`).
- **Task Completion Rules:** `MOCK_TEST` tasks require a valid submitted `ExamAttempt` (or explicit completion reference) and cannot be completed merely by clicking a link.
- **Dynamic Replanning:** `POST /api/v1/study-plans/{plan_id}/replan` preserves completed and locked tasks, gently redistributes incomplete tasks into remaining capacity, and creates a proposed `StudyPlanAdjustment` for approval.

## 3. Enterprise Study Calendar (`/dashboard/study-calendar`)
- Displays UTC-stored schedules in `Asia/Kolkata` (IST) across Agenda, Week, and Month views, supports custom study events, and provides `.ics` export (`GET /api/v1/study-calendar/export`).
