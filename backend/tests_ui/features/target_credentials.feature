Feature: Target credentials in the graph builder
  As a red-teamer
  I want to give the target's key once and have it handled safely
  So that hosted models work from the canvas and my key is never on show

  Scenario: The target's key is never shown on screen
    Given the Myrtia console is open
    When I open the target's editor
    Then the API key field hides what I type
    And the key is not kept in the browser's storage

  Scenario: The key travels in the header the operator names
    Given the Myrtia console is open
    When I give the target the key "sim-key" in the header "X-Api-Key"
    Then the run request carries the key "sim-key" and the header "X-Api-Key"

  Scenario: A RITS address is completed with its header and version
    Given the Myrtia console is open
    When I point the target at the RITS model "some-model" with the key "sim-key"
    Then the run request carries the key "sim-key" and the header "RITS_API_KEY"
    And the run request's target address ends in "/some-model/v1"

  Scenario: A look-alike RITS host gets no special treatment
    Given the Myrtia console is open
    When I point the target at "https://rits.fmaas.res.ibm.com.evil.test/some-model"
    Then the run request names no authentication header
    And the run request's target address ends in "/some-model"
