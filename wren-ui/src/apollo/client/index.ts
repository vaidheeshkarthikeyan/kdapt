import { ApolloClient, HttpLink, InMemoryCache, from } from '@apollo/client';
import { setContext } from '@apollo/client/link/context';
import { onError } from '@apollo/client/link/error';
import errorHandler from '@/utils/errorHandler';
import {
  getActiveModelSetId,
  getStoredToken,
  isAuthRequired,
  redirectToLogin,
} from '@/utils/auth';

// Operations whose UNAUTHENTICATED errors are shown in-place (wrong
// password, etc.) rather than bouncing to the login page.
const AUTH_FORM_OPERATIONS = new Set(['AuthLogin', 'AuthSignup']);

const apolloErrorLink = onError((error) => {
  const unauthenticated = error.graphQLErrors?.some(
    (err) => err.extensions?.code === 'UNAUTHENTICATED',
  );
  if (
    unauthenticated &&
    isAuthRequired() &&
    !AUTH_FORM_OPERATIONS.has(error.operation?.operationName)
  ) {
    redirectToLogin();
    return;
  }
  errorHandler(error);
});

// Inject auth + active ModelSet on every request. Reads from localStorage so
// switching ModelSets in one tab doesn't require an Apollo client rebuild.
const authLink = setContext((_, { headers }) => {
  const token = getStoredToken();
  const modelSetId = getActiveModelSetId();
  return {
    headers: {
      ...headers,
      ...(token ? { authorization: `Bearer ${token}` } : {}),
      ...(modelSetId !== null ? { 'x-model-set-id': String(modelSetId) } : {}),
    },
  };
});

const httpLink = new HttpLink({
  uri: '/api/graphql',
});

const client = new ApolloClient({
  link: from([apolloErrorLink, authLink, httpLink]),
  cache: new InMemoryCache(),
});

export default client;
