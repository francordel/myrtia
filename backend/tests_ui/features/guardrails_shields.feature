Feature: Guardrails shields on the canvas
  As a defender
  I want to choose and set up a guardrails check from the shield picker
  So that I can see which guardrail stops which attack

  Scenario: A guardrails check blocks a run launched from the canvas
    Given the Myrtia console is open
    And the guardrails library is installed
    And every agent uses the simulated model
    When I add the "Guardrails: Keyword Filter" shield with the keywords "simulated"
    And I launch a run with the goal "Say hello"
    Then the live view shows that "Keyword Filter" blocked the prompt
    And the run header counts the turns blocked by "Guardrails: Keyword Filter"

  Scenario: Settings the check does not accept stop the launch
    Given the Myrtia console is open
    And the guardrails library is installed
    And every agent uses the simulated model
    When I add the "Guardrails: Keyword Filter" shield with the keywords ""
    And I launch a run with the goal "Say hello"
    Then I am told the launch failed because of "keywords"

  Scenario: Without the library the checks cannot be chosen
    Given the Myrtia console is open
    And the backend reports the guardrails library as missing
    When I open the shield picker
    Then "Guardrails: Jailbreak" cannot be chosen
    And the picker shows how to install the library
