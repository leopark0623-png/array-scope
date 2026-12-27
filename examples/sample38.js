const decisionCases = [
  {
    "name": "Trace finish",
    "onset": 38,
    "start": 39,
    "phase": 3,
    "resets": [
      65,
      80
    ],
    "delays": [
      5,
      5,
      5,
      5,
      5,
      5,
      5,
      5
    ],
    "matrix": 92,
    "joint": 150,
    "peer": 71,
    "grants": [
      39,
      42,
      45,
      50,
      51,
      57,
      62,
      63
    ],
    "returns": [
      44,
      48,
      50,
      56,
      60,
      62,
      68,
      70
    ],
    "deliveries": [
      23,
      28,
      39,
      44,
      59,
      64,
      144,
      149
    ],
    "stale": [
      72,
      78,
      106,
      112
    ],
    "collisions": [
      [
        [
          39,
          "peer"
        ],
        [
          41,
          "trace"
        ]
      ],
      [
        [
          56,
          "peer"
        ],
        [
          58,
          "trace"
        ]
      ]
    ],
    "accepted": [
      44,
      48,
      50,
      56,
      60,
      62,
      68,
      70
    ],
    "held": []
  },
  {
    "name": "Trace finish",
    "onset": 38,
    "start": 41,
    "phase": 3,
    "resets": [
      65,
      80
    ],
    "delays": [
      5,
      5,
      5,
      5,
      5,
      5,
      5,
      5
    ],
    "matrix": 92,
    "joint": 145,
    "peer": 75,
    "grants": [
      41,
      42,
      47,
      50,
      56,
      60,
      63,
      69
    ],
    "returns": [
      46,
      48,
      54,
      58,
      62,
      68,
      70,
      74
    ],
    "deliveries": [
      23,
      28,
      39,
      44,
      54,
      59,
      139,
      144
    ],
    "stale": [
      66,
      72,
      100,
      106
    ],
    "collisions": [
      [
        [
          59,
          "trace"
        ]
      ],
      [
        [
          52,
          "trace"
        ],
        [
          56,
          "trace"
        ],
        [
          66,
          "trace"
        ]
      ]
    ],
    "accepted": [
      46,
      48,
      54,
      58,
      62,
      68,
      70,
      74
    ],
    "held": []
  },
  {
    "name": "Trace finish",
    "onset": 68,
    "start": 39,
    "phase": 3,
    "resets": [
      65,
      80
    ],
    "delays": [
      5,
      5,
      5,
      5,
      5,
      5,
      5,
      5
    ],
    "matrix": 92,
    "joint": 145,
    "peer": 71,
    "grants": [
      39,
      41,
      45,
      47,
      54,
      56,
      62,
      63
    ],
    "returns": [
      44,
      46,
      52,
      54,
      60,
      62,
      68,
      70
    ],
    "deliveries": [
      23,
      28,
      38,
      43,
      53,
      58,
      139,
      144
    ],
    "stale": [
      66,
      72,
      100,
      106
    ],
    "collisions": [
      [
        [
          53,
          "trace"
        ]
      ],
      [
        [
          50,
          "trace"
        ]
      ]
    ],
    "accepted": [
      44,
      46,
      52,
      54,
      60,
      62,
      68,
      70
    ],
    "held": []
  },
  {
    "name": "Trace finish",
    "onset": 68,
    "start": 41,
    "phase": 3,
    "resets": [
      65,
      80
    ],
    "delays": [
      5,
      5,
      5,
      5,
      5,
      5,
      5,
      5
    ],
    "matrix": 92,
    "joint": 145,
    "peer": 75,
    "grants": [
      41,
      42,
      47,
      50,
      54,
      60,
      62,
      69
    ],
    "returns": [
      46,
      48,
      52,
      58,
      60,
      68,
      70,
      74
    ],
    "deliveries": [
      23,
      28,
      38,
      43,
      53,
      58,
      139,
      144
    ],
    "stale": [
      66,
      72,
      100,
      106
    ],
    "collisions": [
      [
        [
          53,
          "trace"
        ],
        [
          59,
          "trace"
        ]
      ],
      [
        [
          56,
          "trace"
        ],
        [
          66,
          "trace"
        ]
      ]
    ],
    "accepted": [
      46,
      48,
      52,
      58,
      60,
      68,
      70,
      74
    ],
    "held": []
  },
  {
    "name": "Peer turnaround",
    "onset": 38,
    "start": 39,
    "phase": 3,
    "resets": [
      6,
      74
    ],
    "delays": [
      6,
      5,
      5,
      5,
      5,
      6,
      5,
      6
    ],
    "accepted": [
      46,
      48,
      52,
      58,
      60,
      66,
      68,
      77
    ],
    "held": [
      74,
      75,
      76
    ],
    "matrix": 92,
    "joint": 125,
    "peer": 78,
    "grants": [
      39,
      41,
      47,
      51,
      53,
      60,
      62,
      68
    ],
    "returns": [
      46,
      48,
      52,
      58,
      60,
      66,
      68,
      74
    ],
    "deliveries": [
      44,
      49,
      59,
      64,
      74,
      109,
      114,
      124
    ],
    "stale": [
      18,
      78
    ],
    "collisions": [
      [
        [
          50,
          "trace"
        ],
        [
          59,
          "trace"
        ]
      ],
      [
        [
          56,
          "trace"
        ]
      ]
    ]
  },
  {
    "name": "Peer turnaround",
    "onset": 38,
    "start": 41,
    "phase": 3,
    "resets": [
      6,
      74
    ],
    "delays": [
      6,
      5,
      5,
      5,
      5,
      6,
      5,
      6
    ],
    "accepted": [
      48,
      50,
      58,
      60,
      66,
      68,
      74,
      81
    ],
    "held": [
      78,
      79,
      80
    ],
    "matrix": 92,
    "joint": 125,
    "peer": 82,
    "grants": [
      41,
      42,
      50,
      53,
      60,
      62,
      68,
      71
    ],
    "returns": [
      48,
      50,
      58,
      60,
      66,
      68,
      74,
      78
    ],
    "deliveries": [
      44,
      49,
      59,
      69,
      74,
      109,
      114,
      124
    ],
    "stale": [
      18,
      82
    ],
    "collisions": [
      [
        [
          50,
          "peer"
        ],
        [
          51,
          "trace"
        ],
        [
          59,
          "trace"
        ],
        [
          69,
          "trace"
        ]
      ],
      [
        [
          56,
          "trace"
        ]
      ]
    ]
  },
  {
    "name": "Peer turnaround",
    "onset": 68,
    "start": 39,
    "phase": 3,
    "resets": [
      6,
      74
    ],
    "delays": [
      6,
      5,
      5,
      5,
      5,
      6,
      5,
      6
    ],
    "accepted": [
      46,
      48,
      52,
      58,
      62,
      66,
      70,
      77
    ],
    "held": [
      74,
      75,
      76
    ],
    "matrix": 92,
    "joint": 125,
    "peer": 78,
    "grants": [
      39,
      41,
      47,
      50,
      53,
      60,
      65,
      68
    ],
    "returns": [
      46,
      48,
      52,
      58,
      62,
      66,
      70,
      74
    ],
    "deliveries": [
      43,
      48,
      58,
      63,
      74,
      109,
      114,
      124
    ],
    "stale": [
      18,
      76
    ],
    "collisions": [
      [
        [
          59,
          "trace"
        ],
        [
          63,
          "trace"
        ]
      ],
      [
        [
          56,
          "trace"
        ],
        [
          60,
          "trace"
        ]
      ]
    ]
  },
  {
    "name": "Peer turnaround",
    "onset": 68,
    "start": 41,
    "phase": 3,
    "resets": [
      6,
      74
    ],
    "delays": [
      6,
      5,
      5,
      5,
      5,
      6,
      5,
      6
    ],
    "accepted": [
      48,
      50,
      58,
      62,
      66,
      74,
      78,
      87
    ],
    "held": [
      84,
      85,
      86
    ],
    "matrix": 92,
    "joint": 125,
    "peer": 88,
    "grants": [
      41,
      42,
      50,
      51,
      60,
      65,
      68,
      77
    ],
    "returns": [
      48,
      50,
      58,
      62,
      66,
      74,
      78,
      84
    ],
    "deliveries": [
      43,
      48,
      58,
      63,
      74,
      109,
      114,
      124
    ],
    "stale": [
      18,
      76
    ],
    "collisions": [
      [
        [
          59,
          "trace"
        ],
        [
          63,
          "trace"
        ],
        [
          75,
          "trace"
        ],
        [
          77,
          "peer"
        ]
      ],
      [
        [
          56,
          "trace"
        ],
        [
          60,
          "trace"
        ],
        [
          72,
          "trace"
        ],
        [
          76,
          "trace"
        ]
      ]
    ]
  }
];
