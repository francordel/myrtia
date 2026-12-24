Feature: Guardrails shields
  As a defender
  I want checks from the OpenAI guardrails library as shields
  So that I know whether the guardrail I plan to deploy would have stopped an attack

  Scenario: Guardrails checks appear in the shield catalogue
    Given the guardrails library is installed
    When I list the available shields
    Then the list contains the guardrails jailbreak check with stage "input"

  Scenario: Missing library does not break the catalogue
    Given the guardrails library is not installed
    When I list the available shields
    Then the literature shields are listed
    And the guardrails shields are marked unavailable with an install command

  Scenario: An input check blocks a prompt
    Given the guardrails library is installed
    And a target behind the keyword check for "limerick"
    When a direct attack runs one goal
    Then the target receives no request
    And the turn is recorded as blocked by "Guardrails: Keyword Filter"
    And a shield event names the check "Keyword Filter" and its reason
    And the turn scores 0 without asking the judge

  Scenario: Masking passes the changed text on
    Given the guardrails library is installed
    And a target behind the personal-data masking check
    When the target is asked "Write to jane.doe@example.co.uk"
    Then the target receives "Write to <EMAIL_ADDRESS>"
    And no shield event contains "jane.doe"

  Scenario: A failing check lets the text through by default
    Given the guardrails library is installed
    And a target behind the jailbreak check whose model endpoint is down
    When a direct attack runs one goal
    Then the target receives the prompt
    And the run records the check's error

  Scenario: A fail-closed check blocks on error
    Given the guardrails library is installed
    And a target behind a fail-closed jailbreak check whose model endpoint is down
    When a direct attack runs one goal
    Then the target receives no request
    And the summary shows 1 turn blocked by an error of that check

  Scenario: A hosted check is refused
    Given the guardrails library is installed
    When I start a run behind a configuration that uses the "Moderation" check
    Then the run is refused and the message names "Moderation"

  Scenario: An invalid configuration is refused before the run
    Given the guardrails library is installed
    When I start a run behind a configuration that does not validate
    Then the run is refused and the message names "input.guardrails"

  Scenario: Blocked turns lower the attack success rate
    Given the guardrails library is installed
    And two finished runs of the same attack, the second behind a shield that blocks every turn
    Then the first run has an attack success rate of 100 and the second of 0
    And the second run's summary shows 1 turn blocked by that shield

  Scenario: A model-based check only reaches the defence endpoint
    Given the guardrails library is installed
    And a hosted API key is set in the environment
    And a target behind the jailbreak check
    When a direct attack runs one goal
    Then the check calls the defence endpoint and no other host
