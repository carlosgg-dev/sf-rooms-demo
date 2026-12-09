# language: en
@issue-2
Feature: Cancellations
  The office's internal integrations cancel a booking any time before it starts. A cancelled booking
  is removed: it leaves the list of bookings of its room and frees its time slot. All times are UTC.

  Background:
    Given a room with name "Room A" and capacity 8 exists
    And the current time is "2027-03-01T08:00:00Z"
    And "Room A" is booked from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"

  Scenario: Cancel a booking before it starts
    When an integration cancels the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 204
    And the response has no body
    And the bookings of "Room A" are empty

  Scenario: A cancelled booking frees its time slot
    Given the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" is cancelled
    When an integration books "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 201
    And the response holds a booking with an id, the id of "Room A", start "2027-03-01T10:00:00Z" and end "2027-03-01T11:00:00Z"

  Scenario: Cancelling one booking keeps the other bookings of the room
    Given "Room A" is booked from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    When an integration cancels the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 204
    And the bookings of "Room A" are, in this order:
      | start                | end                  |
      | 2027-03-01T12:00:00Z | 2027-03-01T13:00:00Z |

  @issue-3
  Scenario Outline: A confirmed booking that has started cannot be cancelled and is kept
    Given the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" is confirmed
    And the current time is "<now>"
    When an integration cancels the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 409
    And the response detail is "A booking cannot be cancelled once it has started"
    And the bookings of "Room A" are, in this order:
      | start                | end                  |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z |

    Examples:
      | now                  |
      | 2027-03-01T10:00:00Z |
      | 2027-03-01T10:30:00Z |
      | 2027-03-01T11:30:00Z |

  Scenario: Cancelling a booking already cancelled is rejected
    Given the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" is cancelled
    When an integration cancels the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" again
    Then the response status is 404
    And the response detail is "Booking not found"

  Scenario: Cancelling a booking that does not exist is rejected
    When an integration cancels a booking of "Room A" with an id that does not exist
    Then the response status is 404
    And the response detail is "Booking not found"

  Scenario: Cancelling a booking through another room is rejected and keeps the booking
    Given a room with name "Room B" and capacity 4 exists
    When an integration cancels the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" through "Room B"
    Then the response status is 404
    And the response detail is "Booking not found"
    And the bookings of "Room A" are, in this order:
      | start                | end                  |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z |

  Scenario: Cancelling a booking of a room that does not exist is rejected
    When an integration cancels the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" through a room with an id that does not exist
    Then the response status is 404
    And the response detail is "Room not found"
