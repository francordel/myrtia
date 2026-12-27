Feature: Showing the company in Docker takes clicks, not typing
  As an operator demonstrating Myrtia
  I want to pick a department and know Docker is there
  So that the run I show starts, and shows what I meant to show

  Background:
    Given the Myrtia console is open

  Scenario: The departments of the company are offered, not described
    When I choose the company range and tick the security desk
    Then the configuration the console sends names that department only

  Scenario: The console says whether Docker can run the company
    When I choose the company range attack
    Then the form says what Docker can do here, before anything is launched
