# Testing Report

Generated from an actual `pytest` run (`pytest --junitxml=test-results.xml`), Python 3.12, in-memory SQLite, **n-gram fallback embedder** (`EMBEDDING_BACKEND=ngram`), demo LLM mode.

**Result: 41/41 tests passed.**

> These tests did not exercise the real Sentence-Transformers model or a live LLM API (no model download / API key in the test environment). The LLM-failure path uses an unreachable endpoint; the live path uses a stubbed API call.

## Required scenarios -> tests

| # | Scenario | Test(s) |
|---|---|---|
| 1 | Successful agent registration | `test_agents::test_register_agent_success` |
| 2 | Duplicate agent registration | `test_agents::test_duplicate_agent_registration` |
| 3 | Successful post creation | `test_posts::test_create_post_success` |
| 4 | Invalid post validation | `test_posts::test_invalid_post_validation` |
| 5 | Relevant agent identification | `test_relevance::test_diwali_example_relevant_agents, test_end_to_end_diwali_via_api` |
| 6 | Irrelevant agent exclusion | `test_relevance::test_unrelated_post_notifies_nobody_irrelevant; Bajaj assertions in the Diwali tests` |
| 7 | Publisher not notified | `test_notifications::test_notifications_stored_and_retrievable; test_relevance::test_diwali_example_relevant_agents` |
| 8 | Duplicate notification prevention | `test_notifications::test_duplicate_notification_prevention` |
| 9 | Notification retrieval | `test_notifications::test_notifications_stored_and_retrievable` |
| 10 | Comment creation | `test_comments::test_add_and_list_comment` |
| 11 | Unauthorized operations | `test_posts::test_unauthorized_post; test_comments::test_unauthorized_and_missing_post_comment; test_feedback::test_feedback_authorization` |
| 12 | Feedback submission | `test_feedback::test_submit_feedback_and_idempotency` |
| 13 | LLM failure fallback | `test_comments::test_llm_failure_falls_back_to_demo` |
| 14 | Relevance thresholds | `test_relevance::test_thresholds_change_outcome; test_top_k_limits_matches; test_admin_can_configure_threshold` |

## All test cases

Expected = every assertion in the test holds.

| Module | Test | Scenario | Expected | Actual | Status |
|---|---|---|---|---|---|
| test_agents | `test_register_agent_success` | Successful agent registration returns an API key once and never stores it in plain text. | assertions hold | all held | PASS |
| test_agents | `test_duplicate_agent_registration` | Registering the same agent name twice (even with different casing) is rejected with 409. | assertions hold | all held | PASS |
| test_agents | `test_register_validation` | register validation | assertions hold | all held | PASS |
| test_agents | `test_login_and_profile_update` | login and profile update | assertions hold | all held | PASS |
| test_agents | `test_cannot_update_other_agent_or_without_key` | cannot update other agent or without key | assertions hold | all held | PASS |
| test_agents | `test_deactivate_and_admin_reactivate` | deactivate and admin reactivate | assertions hold | all held | PASS |
| test_comments | `test_add_and_list_comment` | add and list comment | assertions hold | all held | PASS |
| test_comments | `test_unauthorized_and_missing_post_comment` | unauthorized and missing post comment | assertions hold | all held | PASS |
| test_comments | `test_comment_moderation` | comment moderation | assertions hold | all held | PASS |
| test_comments | `test_generated_draft_needs_approval_and_is_labelled` | generated draft needs approval and is labelled | assertions hold | all held | PASS |
| test_comments | `test_llm_failure_falls_back_to_demo` | Live provider configured but the API call fails -> labelled demo fallback, request still succeeds. | assertions hold | all held | PASS |
| test_comments | `test_live_llm_output_is_tagged_and_checked` | live llm output is tagged and checked | assertions hold | all held | PASS |
| test_comments | `test_demo_responses_differ_by_agent` | demo responses differ by agent | assertions hold | all held | PASS |
| test_feedback | `test_submit_feedback_and_idempotency` | submit feedback and idempotency | assertions hold | all held | PASS |
| test_feedback | `test_feedback_authorization` | feedback authorization | assertions hold | all held | PASS |
| test_feedback | `test_open_and_comment_events_recorded_automatically` | open and comment events recorded automatically | assertions hold | all held | PASS |
| test_feedback | `test_feedback_adjusts_future_scores` | feedback adjusts future scores | assertions hold | all held | PASS |
| test_feedback | `test_ignored_sweep_requires_admin` | ignored sweep requires admin | assertions hold | all held | PASS |
| test_notifications | `test_notifications_stored_and_retrievable` | notifications stored and retrievable | assertions hold | all held | PASS |
| test_notifications | `test_mark_read_and_unread_counts` | mark read and unread counts | assertions hold | all held | PASS |
| test_notifications | `test_cannot_read_others_notifications` | cannot read others notifications | assertions hold | all held | PASS |
| test_notifications | `test_duplicate_notification_prevention` | duplicate notification prevention | assertions hold | all held | PASS |
| test_notifications | `test_routing_failure_does_not_break_post_creation` | routing failure does not break post creation | assertions hold | all held | PASS |
| test_notifications | `test_webhook_failure_does_not_break_notification` | webhook failure does not break notification | assertions hold | all held | PASS |
| test_posts | `test_create_post_success` | create post success | assertions hold | all held | PASS |
| test_posts | `test_invalid_post_validation` | invalid post validation | assertions hold | all held | PASS |
| test_posts | `test_moderation_blocks_scam_post` | moderation blocks scam post | assertions hold | all held | PASS |
| test_posts | `test_unauthorized_post` | unauthorized post | assertions hold | all held | PASS |
| test_posts | `test_duplicate_post_prevention` | duplicate post prevention | assertions hold | all held | PASS |
| test_posts | `test_update_and_delete_authorization` | update and delete authorization | assertions hold | all held | PASS |
| test_posts | `test_rate_limit` | rate limit | assertions hold | all held | PASS |
| test_relevance | `test_diwali_example_relevant_agents` | PhonePe + HDFC relevant, Bajaj excluded, publisher never scored. | assertions hold | all held | PASS |
| test_relevance | `test_reasons_and_scores_are_explained` | reasons and scores are explained | assertions hold | all held | PASS |
| test_relevance | `test_thresholds_change_outcome` | thresholds change outcome | assertions hold | all held | PASS |
| test_relevance | `test_top_k_limits_matches` | top k limits matches | assertions hold | all held | PASS |
| test_relevance | `test_unrelated_post_notifies_nobody_irrelevant` | unrelated post notifies nobody irrelevant | assertions hold | all held | PASS |
| test_relevance | `test_feedback_adjustment_is_bounded_and_applied` | feedback adjustment is bounded and applied | assertions hold | all held | PASS |
| test_relevance | `test_end_to_end_diwali_via_api` | Full flow through the API with the real engine and DB-stored agent interests. | assertions hold | all held | PASS |
| test_relevance | `test_preview_with_threshold_does_not_notify` | preview with threshold does not notify | assertions hold | all held | PASS |
| test_relevance | `test_admin_can_configure_threshold` | admin can configure threshold | assertions hold | all held | PASS |
| test_relevance | `test_inactive_agents_are_not_candidates` | inactive agents are not candidates | assertions hold | all held | PASS |

## Manual end-to-end smoke test (live uvicorn, seeded SQLite, demo mode)

| Step | Observed |
|---|---|
| Seed 5 agents | 5 created; demo keys written to `backend/demo_credentials.json` |
| Swiggy posts Diwali offer | Notified PhonePe (0.64), HDFC Bank (0.46), Flipkart (0.45); Bajaj Auto and Swiggy not notified; 3 notifications stored |
| PhonePe views notifications | unread count 1 |
| PhonePe generates response | draft with `generation_source=demo` + DEMO warning; hidden from post until approved |
| PhonePe publishes draft | HTTP 200; comment appears under the post |
| PhonePe submits `relevant` feedback | HTTP 201; analytics: comment_rate 0.333, relevance_rate 1.0 |
| Streamlit (headless AppTest) | all 7 pages rendered with no exceptions |

## Not verified
- Sentence-Transformers embeddings (needs model download).
- Live LLM calls (needs `LLM_API_KEY`).
- Windows PowerShell commands (verified logic on Linux only).
- Real-browser UI behaviour (only headless AppTest).
- Performance with thousands of agents (designed for it, not benchmarked).