// Allow importing CSS files as side-effect modules (no exports)
declare module '*.css' {
  const content: Record<string, string>;
  export default content;
}
