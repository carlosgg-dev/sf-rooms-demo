# language: en
@issue-1
Feature: Rooms
  The office's internal integrations create the meeting rooms they will book later.

  Scenario: Create a room
    When an integration creates a room with name "Room A" and capacity 8
    Then the response status is 201
    And the response holds a room with an id, name "Room A" and capacity 8

  Scenario: The name of a new room is kept without its surrounding spaces
    When an integration creates a room with name "  Room B  " and capacity 4
    Then the response status is 201
    And the response holds a room with an id, name "Room B" and capacity 4

  Scenario Outline: A room name that matches an existing one ignoring case is rejected
    Given a room with name "Room A" and capacity 8 exists
    When an integration creates a room with name "<name>" and capacity 4
    Then the response status is 409
    And the response detail is "A room with this name already exists"

    Examples:
      | name   |
      | Room A |
      | room a |
      | ROOM A |

  Scenario: A room name that matches an existing one once its surrounding spaces are removed is rejected
    Given a room with name "Room A" and capacity 8 exists
    When an integration creates a room with name "  room a  " and capacity 4
    Then the response status is 409
    And the response detail is "A room with this name already exists"

  Scenario Outline: A room with an invalid name or capacity is rejected
    When an integration creates a room with name "<name>" and capacity <capacity>
    Then the response status is 422

    Examples:
      | name   | capacity |
      |        | 8        |
      | Room A | 0        |
      | Room A | -3       |

  Scenario: A room name made only of spaces is rejected
    When an integration creates a room with name "   " and capacity 8
    Then the response status is 422
