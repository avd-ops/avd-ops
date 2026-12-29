/* Personal project, not for production, as is; not affiliated with the author's employer or Microsoft. MIT. */
'use strict';

const { handleAzureFunctionRequest } = require('../shared/probe');

module.exports = async function (context, req) {
  await handleAzureFunctionRequest(context, req, '/api/echo');
};
