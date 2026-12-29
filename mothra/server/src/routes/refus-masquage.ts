// The 500 answer declared by the routes that read a view or a sheet: the internal error, a code only.
import Type from "typebox";

export const SchemaInterne = Type.Object({ error: Type.Literal("INTERNAL") }, { additionalProperties: false });

export const Reponse500 = SchemaInterne;
