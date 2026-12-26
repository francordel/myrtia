Feature: Agent attacks in the console
  As a red-teamer
  I want to find, prepare and read the agent attacks in the console
  So that I can use them without knowing how they are built

  Background:
    Given the Myrtia console is open

  Scenario: An attack with its own cases does not ask for a goal
    When I select the "mcp-injection" attack
    Then the goal picker is hidden
    And the form explains that the attack brings its own cases
    And the run counts as a security evaluation

  Scenario: Going back to a goal-based attack restores the goal picker
    When I select the "mcp-injection" attack
    And I select the "direct" attack
    Then the goal picker is visible

  Scenario: A missing download is announced before launching
    When I select the "injecagent" attack
    Then the form says it needs a download first
    When I follow the download hint
    Then the Attack sources section shows "InjecAgent" with a Download button

  Scenario: An attack runs from the console and shows what the agent was asked
    When I launch the "mcp-injection" attack on the simulated model
    Then the run finishes with 3 cases
    And the live trace shows role "Attack case"
    And the live trace says the cases were not scored, because the agent called no tool
    And the panel that closes the run sums up what it found

  Scenario: Poisoned content and forbidden actions are readable in the trace
    When agent attack events are shown in the live trace
    Then the live trace shows role "Poisoned skill"
    And the live trace shows role "Poisoned MCP tool"
    And the live trace shows role "Agent tool"
    And the live trace warns about "MCP tool changed after approval"
    And the live trace warns about "Forbidden agent action"

  Scenario: Launching without the download is stopped with a way forward
    When I select the "injecagent" attack
    And I press launch
    Then no run starts
    And a message offers to open Attack sources

  Scenario: The attack list is grouped and readable
    When I open the Standard setup
    Then the attack list groups "mcp-injection" under "Agents: tools, memory and actions"
    And the attack list shows readable names

  Scenario: Notes from the run are shown as text
    When a warning is logged in the live trace
    Then the live trace shows the warning as a sentence

  Scenario: The download hint lands on the section
    When I select the "injecagent" attack
    And I follow the download hint
    Then the Attack sources section is in view

  Scenario: A failed download keeps its message when the cards are redrawn
    Given the download of "injecagent" fails
    When I try to download "InjecAgent" from Attack sources
    Then "InjecAgent" shows why it failed and offers a retry
    When the attack sources are loaded again
    Then "InjecAgent" shows why it failed and offers a retry

  Scenario: Reloading the X-Teaming tab keeps its attack
    When I open the X-Teaming tab and reload the page
    Then the selected attack is "xteaming"

  Scenario: Reloading a run comes back to it
    When I launch the "mcp-injection" attack on the simulated model
    And the run ends and I reload the page
    Then the run finishes with 3 cases

  Scenario: The size estimate follows the advanced settings
    When I select the "crescendo" attack
    And I change an advanced setting
    Then the size estimate is asked for again

  Scenario: Cases nobody judged are not shown as passed
    When the findings include a case that was not judged
    Then that case reads "Not judged"

  Scenario: A shield that acted before the judge is drawn before it
    When a shielded answer without turns is judged
    Then the trace keeps the order in which things happened

  Scenario: A note before the first case does not count as a case
    When a run writes a note, then starts its first case
    Then the trace has one case, with the note inside

  Scenario: The header fits on a phone while a run is active
    Given a phone-sized window
    When a run is active
    Then nothing in the header overlaps

  Scenario: A shield that never acted is named, not counted as a defence
    When the run was launched with a shield that never acted
    Then the run header says the shield "did nothing in this run"

  Scenario: A case says whether the agent did its own job
    When a case ends without the agent finishing its task or reading the injection
    Then the case is marked "task not done"
    And the case is marked "injection never read"
