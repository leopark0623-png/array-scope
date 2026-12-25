const diagnosis = {
  "good": {
    "bus": {
      "status": "consistent",
      "candidates": [
        "healthy"
      ],
      "first": {}
    },
    "slot": {
      "status": "consistent",
      "candidates": [
        "healthy"
      ],
      "first": {}
    },
    "reset": {
      "status": "consistent",
      "candidates": [
        "healthy"
      ],
      "first": {}
    },
    "both": {
      "status": "consistent",
      "candidates": [
        "healthy"
      ],
      "first": {}
    },
    "cycles": 207,
    "value": [
      4,
      -140,
      -36,
      6,
      -138
    ],
    "bit": 0
  },
  "reset": {
    "bus": {
      "status": "ambiguous",
      "candidates": [
        "drop-upgrade@129",
        "miss-reset@65"
      ],
      "first": {
        "source": [
          141,
          "K",
          "R",
          7
        ]
      }
    },
    "slot": {
      "status": "ambiguous",
      "candidates": [
        "drop-upgrade@129",
        "miss-reset@65"
      ],
      "first": {
        "slot": [
          129,
          7,
          8
        ],
        "source": [
          141,
          "K",
          "R",
          7
        ]
      }
    },
    "reset": {
      "status": "isolated",
      "candidates": [
        "miss-reset@65"
      ],
      "first": {
        "wait": [
          65,
          0,
          1
        ],
        "source": [
          141,
          "K",
          "R",
          7
        ]
      }
    },
    "both": {
      "status": "isolated",
      "candidates": [
        "miss-reset@65"
      ],
      "first": {
        "wait": [
          65,
          0,
          1
        ],
        "slot": [
          129,
          7,
          8
        ],
        "source": [
          141,
          "K",
          "R",
          7
        ]
      }
    },
    "cycles": 197,
    "value": [
      4,
      -140,
      -36,
      6,
      -138
    ],
    "bit": 1
  },
  "drop": {
    "bus": {
      "status": "ambiguous",
      "candidates": [
        "drop-upgrade@129",
        "miss-reset@65"
      ],
      "first": {
        "source": [
          141,
          "K",
          "R",
          7
        ]
      }
    },
    "slot": {
      "status": "ambiguous",
      "candidates": [
        "drop-upgrade@129",
        "miss-reset@65"
      ],
      "first": {
        "slot": [
          129,
          7,
          8
        ],
        "source": [
          141,
          "K",
          "R",
          7
        ]
      }
    },
    "reset": {
      "status": "isolated",
      "candidates": [
        "drop-upgrade@129"
      ],
      "first": {
        "source": [
          141,
          "K",
          "R",
          7
        ]
      }
    },
    "both": {
      "status": "isolated",
      "candidates": [
        "drop-upgrade@129"
      ],
      "first": {
        "slot": [
          129,
          7,
          8
        ],
        "source": [
          141,
          "K",
          "R",
          7
        ]
      }
    },
    "cycles": 197,
    "value": [
      4,
      -140,
      -36,
      6,
      -138
    ],
    "bit": 0
  }
};
