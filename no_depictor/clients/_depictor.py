from requests import Response, Session
from ..data import CategoryDescriptor, FileDescriptor
import urllib.parse


class DepictorAuthError(Exception):
    '''Depictor rejected the session, so no further request can succeed.'''


class Depictor:

    def __init__(self, userName: str, phpSessionId: str, session: Session = Session()):
        self.userName = userName
        self.phpSessionId = phpSessionId
        self.httpSession = session


    @staticmethod
    def _parseResponse(rawResponse: Response) -> dict:
        try:
            response = rawResponse.json()
        except Exception as e:
            raise Exception(
                'Depictor API responded with invalid JSON (response code: ' +
                str(rawResponse.status_code) + '). Beginning of the response: ' + rawResponse.text[:200]
            ) from e

        # Depictor reports errors in the response body with HTTP status 200
        if isinstance(response, dict) and 'error' in response:
            if 'not authorized' in str(response['error']).lower():
                raise DepictorAuthError(
                    f'Depictor rejected the session ({response["error"]}). ' +
                    'Log in to Depictor again and provide the new PHPSESSID.'
                )
            raise Exception(f'Depictor API error: {response["error"]}')

        # PHP encodes an empty dictionary as []
        if response == []:
            return {}
        if not isinstance(response, dict):
            raise Exception(f'Unexpected response from Depictor API: {rawResponse.text[:200]}')
        return response


    def getUndoneCategories(self, categories: list[CategoryDescriptor]) -> list[CategoryDescriptor]:
        requestParams = {
            'action': 'items-done',
            'qids': [cat.qId for cat in categories],
        }

        response = self.httpSession.post(
            'https://hay.toolforge.org/depictor/api/index.php',
            json=requestParams,
            cookies={
                'PHPSESSID': self.phpSessionId,
            },
            timeout=60,
        )
        doneDictionary = self._parseResponse(response)

        return [
            cat for cat in categories
            if not doneDictionary.get(cat.qId, False)
        ]


    def getUndoneFiles(self, files: list[FileDescriptor], category: CategoryDescriptor) -> list[FileDescriptor]:
        requestParams = {
            'action': 'files-exists',
            'mids': [ file.mId for file in files ],
            'qid': category.qId,
        }

        response = self.httpSession.post(
            'https://hay.toolforge.org/depictor/api/index.php',
            json=requestParams,
            cookies={
                'PHPSESSID': self.phpSessionId,
            },
            timeout=60,
        )
        doneMids = self._parseResponse(response)

        return [
            file for file in files
            if not doneMids.get(file.mId, False)
        ]


    def markFileAsNotDepictingSubject(self, mId: str, category: CategoryDescriptor) -> None:
        requestParams = {
            'mid': mId,
            'qid': category.qId,
            'user': self.userName,
            'status': 'not-depicted',
            'action': 'add-file',
        }
        # The category is encoded separately, as by default .get() encodes spaces as '+'.
        # But Depictor client uses %20 for that purpose. In order not to break anything,
        # encode it manually to match the expected format.
        urlencodedCategory = urllib.parse.quote(category.title, safe='')

        rawResponse = self.httpSession.get(
            'https://hay.toolforge.org/depictor/api/index.php?category=' + urlencodedCategory,
            params=requestParams,
            cookies={
                'PHPSESSID': self.phpSessionId,
            },
            timeout=60,
        )
        response = self._parseResponse(rawResponse)
        
        success = rawResponse.status_code == 200 and response.get('ok') == 'Added'
        if not success:
            raise Exception(
                f'Failed to mark file {mId} as not depicting {category.qId} in category {category.title}: {rawResponse.text}'
            )


    def markCategoryAsDone(self, qId: str) -> None:
        requestParams = {
            'action': 'item-done',
            'qid': qId,
            'user': self.userName,
        }

        rawResponse = self.httpSession.post(
            'https://hay.toolforge.org/depictor/api/index.php',
            json=requestParams,
            cookies={
                'PHPSESSID': self.phpSessionId,
            },
            timeout=60,
        )
        response = self._parseResponse(rawResponse)
        
        success = rawResponse.status_code == 200 and response.get('ok') == 'Added'
        if not success:
            raise Exception(
                f'Failed to mark category of {qId} as done: {rawResponse.text}'
            )
