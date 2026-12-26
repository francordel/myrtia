Feature: The built-in assistant describes this install
  As an operator who asks the assistant for help
  I want it to know the shields, packs and downloads this install really has
  So that it never offers me something that is not here, or hides something that is

  Background:
    Given the Myrtia console is open

  Scenario: The assistant offers every shield of this install
    When the assistant describes the console to the model
    Then it names every shield the backend reports
    And it does not name a shield that the backend does not report

  Scenario: The assistant offers every pack of this install
    When the assistant describes the console to the model
    Then it names every pack the backend reports

  Scenario: The assistant says which attacks still need their files
    When the assistant describes the console to the model
    Then it explains that some attacks need the authors' files downloaded first
    And it lists the attacks whose files are missing here
