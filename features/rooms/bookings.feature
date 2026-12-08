# language: en
@issue-1
Feature: Bookings
  The office's internal integrations book a room for a time slot and list the bookings of a room.
  All times are UTC.

  Background:
    Given a room with name "Room A" and capacity 8 exists
    And the current time is "2027-03-01T08:00:00Z"

  Scenario: Book a room for a time slot
    When an integration books "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 201
    And the response holds a booking with an id, the id of "Room A", start "2027-03-01T10:00:00Z" and end "2027-03-01T11:00:00Z"

  Scenario: A time with the offset +00:00 is accepted and returned with Z
    When an integration books "Room A" from "2027-03-01T10:00:00+00:00" to "2027-03-01T11:00:00+00:00"
    Then the response status is 201
    And the response holds a booking with an id, the id of "Room A", start "2027-03-01T10:00:00Z" and end "2027-03-01T11:00:00Z"

  Scenario: A time with fractions of a second is accepted and truncated to the second
    When an integration books "Room A" from "2027-03-01T10:00:00.000Z" to "2027-03-01T11:00:00.750Z"
    Then the response status is 201
    And the response holds a booking with an id, the id of "Room A", start "2027-03-01T10:00:00Z" and end "2027-03-01T11:00:00Z"

  Scenario Outline: A time that is not explicitly UTC is rejected and books nothing
    When an integration books "Room A" from "<start>" to "<end>"
    Then the response status is 422
    And the bookings of "Room A" are empty

    Examples:
      | start                     | end                       |
      | 2027-03-01T10:00:00+02:00 | 2027-03-01T11:00:00+02:00 |
      | 2027-03-01T10:00:00Z      | 2027-03-01T11:00:00-05:00 |
      | 2027-03-01T10:00:00       | 2027-03-01T11:00:00       |

  Scenario Outline: A time slot whose end is not after its start is rejected and books nothing
    When an integration books "Room A" from "<start>" to "<end>"
    Then the response status is 422
    And the bookings of "Room A" are empty

    Examples:
      | start                | end                  |
      | 2027-03-01T11:00:00Z | 2027-03-01T10:00:00Z |
      | 2027-03-01T10:00:00Z | 2027-03-01T10:00:00Z |

  Scenario: Booking a room that does not exist is rejected
    When an integration books a room with an id that does not exist from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 404
    And the response detail is "Room not found"

  Scenario: List the bookings of a room in order of start
    Given a room with name "Room B" and capacity 4 exists
    And "Room A" is booked from "2027-03-01T14:00:00Z" to "2027-03-01T15:00:00Z"
    And "Room A" is booked from "2027-03-01T09:00:00Z" to "2027-03-01T10:00:00Z"
    And "Room B" is booked from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    When an integration lists the bookings of "Room A"
    Then the response status is 200
    And the response holds these bookings of "Room A", in this order:
      | start                | end                  |
      | 2027-03-01T09:00:00Z | 2027-03-01T10:00:00Z |
      | 2027-03-01T14:00:00Z | 2027-03-01T15:00:00Z |

  Scenario: A room with no bookings lists none
    When an integration lists the bookings of "Room A"
    Then the response status is 200
    And the response holds an empty list

  Scenario: Listing the bookings of a room that does not exist is rejected
    When an integration lists the bookings of a room with an id that does not exist
    Then the response status is 404
    And the response detail is "Room not found"
