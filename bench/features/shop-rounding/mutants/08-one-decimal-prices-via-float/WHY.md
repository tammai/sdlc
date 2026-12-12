Reads the digits of a two-decimal price ("19.99") but sends "8.2" and "4.1" through the old float conversion, which still comes out a cent short (819 and 409).
