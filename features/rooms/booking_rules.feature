# language: en
@issue-2
Feature: Booking rules
  The API rejects bookings that make no sense: one that overlaps another booking of the same room,
  one longer than 8 hours and one that starts before the current time. All times are UTC.

  Background:
    Given a room with name "Room A" and capacity 8 exists
    And the current time is "2027-03-01T08:00:00Z"
    And "Room A" is booked from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"

  Scenario Outline: A booking that overlaps another booking of the same room is rejected and books nothing
    When an integration books "Room A" from "<start>" to "<end>"
    Then the response status is 409
    And the response detail is "The room is already booked for this time slot"
    And the bookings of "Room A" are, in this order:
      | start                | end                  |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z |

    Examples:
      | start                | end                  |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z |
      | 2027-03-01T09:30:00Z | 2027-03-01T10:30:00Z |
      | 2027-03-01T10:30:00Z | 2027-03-01T11:30:00Z |
      | 2027-03-01T10:15:00Z | 2027-03-01T10:45:00Z |
      | 2027-03-01T09:00:00Z | 2027-03-01T12:00:00Z |

  Scenario Outline: A booking that starts when another ends, or ends when another starts, is accepted
    When an integration books "Room A" from "<start>" to "<end>"
    Then the response status is 201
    And the response holds a booking with an id, the id of "Room A", start "<start>" and end "<end>"

    Examples:
      | start                | end                  |
      | 2027-03-01T11:00:00Z | 2027-03-01T12:00:00Z |
      | 2027-03-01T09:00:00Z | 2027-03-01T10:00:00Z |

  Scenario: Another room can be booked for the same time slot
    Given a room with name "Room B" and capacity 4 exists
    When an integration books "Room B" from "2027-03-01T10:00:00Z" to "2027-03-01T11:00:00Z"
    Then the response status is 201
    And the response holds a booking with an id, the id of "Room B", start "2027-03-01T10:00:00Z" and end "2027-03-01T11:00:00Z"

  Scenario: A booking of exactly 8 hours is accepted
    When an integration books "Room A" from "2027-03-01T12:00:00Z" to "2027-03-01T20:00:00Z"
    Then the response status is 201
    And the response holds a booking with an id, the id of "Room A", start "2027-03-01T12:00:00Z" and end "2027-03-01T20:00:00Z"

  Scenario Outline: A booking longer than 8 hours is rejected and books nothing
    When an integration books "Room A" from "<start>" to "<end>"
    Then the response status is 422
    And the bookings of "Room A" are, in this order:
      | start                | end                  |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z |

    Examples:
      | start                | end                  |
      | 2027-03-01T12:00:00Z | 2027-03-01T20:00:01Z |
      | 2027-03-01T12:00:00Z | 2027-03-02T12:00:00Z |

  Scenario Outline: A booking that starts before the current time is rejected and books nothing
    When an integration books "Room A" from "<start>" to "<end>"
    Then the response status is 422
    And the bookings of "Room A" are, in this order:
      | start                | end                  |
      | 2027-03-01T10:00:00Z | 2027-03-01T11:00:00Z |

    Examples:
      | start                | end                  |
      | 2027-03-01T07:59:59Z | 2027-03-01T09:00:00Z |
      | 2027-02-28T12:00:00Z | 2027-02-28T13:00:00Z |

  Scenario: A booking that starts at the current time is accepted
    When an integration books "Room A" from "2027-03-01T08:00:00Z" to "2027-03-01T09:00:00Z"
    Then the response status is 201
    And the response holds a booking with an id, the id of "Room A", start "2027-03-01T08:00:00Z" and end "2027-03-01T09:00:00Z"
