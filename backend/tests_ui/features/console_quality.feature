Feature: The console can be used with a keyboard, a screen reader and a small screen
  As an operator who does not use a mouse, or whose window is small
  I want every control reachable, named and out of the way of the others
  So that the console is usable, not only pretty

  Background:
    Given the Myrtia console is open

  Scenario: The assistant does not sit on top of the controls of the page
    When I look at every control of the run form
    Then none of them is covered by the assistant

  Scenario: Every control of the console says what it is
    When I look at every control of the console
    Then each one carries a name a screen reader can read

  Scenario: The run modes can be chosen with the arrow keys
    When I focus the run mode strip and press the right arrow
    Then the next mode is selected and only it is in the tab order

  Scenario: The topologies can be chosen with the arrow keys
    When I focus the topology strip and press the right arrow
    Then the next topology is selected and only it is in the tab order

  Scenario: Statistics offers a way out when every run is outside the scope
    Given a run that risk reports leave out
    When I open the statistics with the default scope
    Then it offers to widen the scope, and widening it shows the run

  Scenario: A shield the attack cannot use is named before the run is launched
    When I add the tool spotlighting shield to a prompt attack
    Then the launch panel warns that the shield will not act, and naming a shield that fits clears it

  Scenario: Statistics does not average runs with shields with runs without them
    Given one run with a shield and one without
    When I open the statistics with every run in scope
    Then the two are reported apart, and the mixed scope says so

  Scenario: The console's own typefaces really load, with nothing fetched from outside
    When the console has finished loading
    Then its typefaces are ready and its own policy did not block them

  Scenario: The assistant says what it can do before it is asked anything
    When I open the assistant
    Then it explains what it knows and that it launches nothing by itself
    And the suggestions it offers are buttons I can press
