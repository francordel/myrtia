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

  Scenario: The assistant says what it can do before it is asked anything
    When I open the assistant
    Then it explains what it knows and that it launches nothing by itself
    And the suggestions it offers are buttons I can press
