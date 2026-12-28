// The comments above messages, which tell where they show.

export class Comments {
  constructor(ts, checker) {
    this.ts = ts;
    this.checker = checker;
  }

  of(symbol) {
    return this.ts
      .displayPartsToString(symbol.getDocumentationComment(this.checker))
      .replaceAll(/\s+/gu, " ");
  }

  /** Find the comments of groups of messages and of the messages in them, where they
   * are written: the types of the codes come from codes.json, which has none.
   *
   * @returns {(group: string, name: string) => string} the comment of a message, or of
   * its group
   */
  insideOf(symbol) {
    const groups = new Map();
    for (const group of this.partsOf(symbol)) {
      // A group with a file of its own has its comment there.
      const written = this.writtenAt(group);
      const inside = new Map(
        this.partsOf(written).map((part) => [part.name, this.of(part)]),
      );
      groups.set(group.name, { about: this.of(group) || this.of(written), inside });
    }
    return (group, name) =>
      groups.get(group)?.inside.get(name) || groups.get(group)?.about || "";
  }

  /** The symbols in the object that a symbol is. */
  partsOf(symbol) {
    const { ts } = this;
    const value = symbol.valueDeclaration?.initializer;
    return value && ts.isObjectLiteralExpression(value)
      ? value.properties.map(({ name }) => this.checker.getSymbolAtLocation(name))
      : [];
  }

  /** Follow a name to the object that it stands for. */
  writtenAt(symbol) {
    const { ts, checker } = this;
    const declaration = symbol.valueDeclaration;
    const isShort = ts.isShorthandPropertyAssignment(declaration);
    const value = declaration.initializer;
    if (!isShort && !ts.isIdentifier(value)) {
      return symbol;
    }
    const named = isShort
      ? checker.getShorthandAssignmentValueSymbol(declaration)
      : checker.getSymbolAtLocation(value);
    const isImported = (named.flags & ts.SymbolFlags.Alias) !== 0;
    return isImported ? checker.getAliasedSymbol(named) : named;
  }
}
