# language: en
@issue-3
Feature: Booking expiry and confirmation
  A new booking is unconfirmed. The office's internal integrations confirm it before it expires. An
  unconfirmed booking expires a number of minutes after it is created, a number set in `.env`, or at
  its start if that comes first, unless it starts when it is created. An expired booking is removed, like a cancelled one: it leaves the
  list of bookings of its room and frees its time slot. A confirmed booking never expires.
  All times are UTC. In a table of bookings, an empty expires_at means the booking has none.

  Background:
    Given unconfirmed bookings expire 15 minutes after they are created
    And a room with name "Room A" and capacity 8 exists
    And the current time is "2027-03-01T08:00:00Z"
    And "Room A" is booked from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"

  Scenario: A new booking is unconfirmed and says when it expires
    When an integration books "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    Then the response status is 201
    And the response holds the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z", unconfirmed and expiring at "2027-03-01T08:15:00Z"

  Scenario Outline: Confirm a booking before it expires
    Given the current time is "<now>"
    When an integration confirms the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 200
    And the response holds the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z", confirmed

    Examples:
      | now                  |
      | 2027-03-01T08:00:00Z |
      | 2027-03-01T08:14:59Z |

  Scenario: A confirmed booking does not expire and keeps its time slot
    Given the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" is confirmed
    And the current time is "2027-03-01T09:00:00Z"
    When an integration books "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 409
    And the response detail is "The room is already booked for this time slot"
    And the bookings of "Room A" are, in this order:
      | start                | end                  |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z |

  Scenario: The list of bookings shows which are confirmed and when the others expire
    Given "Room A" is booked from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    And the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z" is confirmed
    When an integration lists the bookings of "Room A"
    Then the response status is 200
    And the response holds these bookings of "Room A", in this order:
      | start                | end                  | confirmed | expires_at           |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z | false     | 2027-03-01T08:15:00Z |
      | 2027-03-01T12:00:00Z | 2027-03-01T13:00:00Z | true      |                      |

  Scenario Outline: An unconfirmed booking expires and leaves the list of its room
    Given "Room A" is booked from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    And the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z" is confirmed
    And the current time is "<now>"
    When an integration lists the bookings of "Room A"
    Then the response status is 200
    And the response holds these bookings of "Room A", in this order:
      | start                | end                  | confirmed | expires_at |
      | 2027-03-01T12:00:00Z | 2027-03-01T13:00:00Z | true      |            |

    Examples:
      | now                  |
      | 2027-03-01T08:15:00Z |
      | 2027-03-01T09:30:00Z |

  Scenario: An expired booking frees its time slot
    Given the current time is "2027-03-01T08:15:00Z"
    When an integration books "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 201
    And the response holds the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z", unconfirmed and expiring at "2027-03-01T08:30:00Z"

  Scenario: A booking that starts before its expiry time expires at its start
    Given the current time is "2027-03-01T11:50:00Z"
    When an integration books "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    Then the response status is 201
    And the response holds the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z", unconfirmed and expiring at "2027-03-01T12:00:00Z"

  Scenario: A booking still unconfirmed at its start is removed and frees its time slot
    Given the current time is "2027-03-01T11:50:00Z"
    And "Room A" is booked from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    And the current time is "2027-03-01T12:00:00Z"
    When an integration books "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    Then the response status is 201
    And the response holds the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z", unconfirmed and expiring at "2027-03-01T12:15:00Z"

  Scenario: A booking that starts when it is made expires the set minutes after it is made
    Given the current time is "2027-03-01T12:00:00Z"
    When an integration books "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    Then the response status is 201
    And the response holds the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z", unconfirmed and expiring at "2027-03-01T12:15:00Z"

  Scenario Outline: The current time counts to the second, so a booking made within its start second starts when it is made
    Given the current time is "<now>"
    When an integration books "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    Then the response status is 201
    And the response holds the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z", unconfirmed and expiring at "2027-03-01T12:15:00Z"

    Examples:
      | now                      |
      | 2027-03-01T12:00:00.400Z |
      | 2027-03-01T12:00:00.999Z |

  Scenario: A booking made at a fraction of a second expires the set minutes after that second
    Given the current time is "2027-03-01T08:00:00.700Z"
    When an integration books "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    Then the response status is 201
    And the response holds the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z", unconfirmed and expiring at "2027-03-01T08:15:00Z"

  Scenario: A booking that starts when it is made can be confirmed after its start
    Given the current time is "2027-03-01T12:00:00Z"
    And "Room A" is booked from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    And the current time is "2027-03-01T12:14:59Z"
    When an integration confirms the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    Then the response status is 200
    And the response holds the booking of "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z", confirmed

  Scenario: A booking that starts when it is made and is not confirmed expires and frees its time slot
    Given the current time is "2027-03-01T12:00:00Z"
    And "Room A" is booked from "2027-03-01T12:00:00Z" to "2027-03-01T13:00:00Z"
    And the current time is "2027-03-01T12:15:00Z"
    When an integration books "Room A" from "2027-03-01T12:15:00Z" to "2027-03-01T13:00:00Z"
    Then the response status is 201
    And the response holds the booking of "Room A" from "2027-03-01T12:15:00Z" to "2027-03-01T13:00:00Z", unconfirmed and expiring at "2027-03-01T12:30:00Z"

  Scenario: Confirming an expired booking is rejected
    Given the current time is "2027-03-01T08:15:00Z"
    When an integration confirms the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 404
    And the response detail is "Booking not found"
    And the bookings of "Room A" are empty

  Scenario: Cancelling an expired booking is rejected
    Given the current time is "2027-03-01T08:15:00Z"
    When an integration cancels the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 404
    And the response detail is "Booking not found"

  Scenario: Confirming a booking already confirmed answers it again and changes nothing
    Given the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" is confirmed
    And the current time is "2027-03-01T09:00:00Z"
    When an integration confirms the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" again
    Then the response status is 200
    And the response holds the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z", confirmed

  Scenario: A confirmed booking can still be cancelled before it starts
    Given the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" is confirmed
    And the current time is "2027-03-01T09:00:00Z"
    When an integration cancels the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 204
    And the bookings of "Room A" are empty

  Scenario: A cancelled booking cannot be confirmed
    Given the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" is cancelled
    When an integration confirms the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 404
    And the response detail is "Booking not found"

  Scenario: Confirming a booking that does not exist is rejected
    When an integration confirms a booking of "Room A" with an id that does not exist
    Then the response status is 404
    And the response detail is "Booking not found"

  Scenario: Confirming a booking through another room is rejected and leaves it unconfirmed
    Given a room with name "Room B" and capacity 4 exists
    When an integration confirms the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" through "Room B"
    Then the response status is 404
    And the response detail is "Booking not found"
    And the bookings of "Room A" are, in this order:
      | start                | end                  | confirmed | expires_at           |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z | false     | 2027-03-01T08:15:00Z |

  Scenario: Confirming a booking of a room that does not exist is rejected
    When an integration confirms the booking of "Room A" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z" through a room with an id that does not exist
    Then the response status is 404
    And the response detail is "Room not found"
