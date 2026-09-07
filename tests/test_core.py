import json
import unittest
from unittest.mock import Mock, patch
from brain import tool_router as router
from brain.tool_registry import TOOL_REGISTRY, entry
from brain.tool_validator import validate_arguments
from brain.tools_schema import build_tools_schema
from brain.agent import run_agent, parse_llm_response


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.audit = patch.object(router, '_audit').start()
        self.addCleanup(patch.stopall)
        self.function = Mock(return_value={'success': True})
        self.tool = entry('unused', 'probe', 'test', {'name': {'type': 'string'}}, ('name',), 'CONFIRM')
        self.tool['function'] = self.function
        patch.dict(TOOL_REGISTRY, {'probe': self.tool}).start()

    def test_confirm_required_and_rejected(self):
        for callback in [None, lambda *a: False, lambda *a: 'YES']:
            self.assertFalse(router.execute_tool('probe', {'name': 'a'}, confirm=callback)['success'])
        self.function.assert_not_called()

    def test_confirm_exact_arguments_and_once(self):
        callback = Mock(return_value=True)
        self.assertTrue(router.execute_tool('probe', {'name': 'a'}, confirm=callback)['success'])
        callback.assert_called_once_with('probe', {'name': 'a'})
        self.function.assert_called_once_with(name='a')

    def test_callback_cannot_mutate_execution_arguments(self):
        def confirm(name, args):
            args['name'] = 'changed'
            return True
        router.execute_tool('probe', {'name': 'original'}, confirm=confirm)
        self.function.assert_called_once_with(name='original')

    def test_block_and_unknown_permissions_fail_closed(self):
        for permission in ['BLOCK', 'execute', '', None]:
            self.tool['permission'] = permission
            self.assertFalse(router.execute_tool('probe', {'name': 'a'}, confirm=lambda *a: True)['success'])
        self.function.assert_not_called()

    def test_extra_confirmation_argument_is_rejected(self):
        self.assertFalse(router.execute_tool('probe', {'name': 'a', 'confirmed': True})['success'])
        self.function.assert_not_called()

    def test_invalid_arguments_never_execute(self):
        for args in [[], {'wrong': 1}, {'name': ''}, {'name': None}, {'name': 2}]:
            self.assertFalse(router.execute_tool('probe', args, confirm=lambda *a: True)['success'])
        self.function.assert_not_called()

    def test_limits_and_boolean_not_integer(self):
        for value in [-1, 101, True, 1.5, '50']:
            self.assertFalse(validate_arguments('set_volume', {'level': value})[0])
        self.assertTrue(validate_arguments('set_volume', {'level': 50})[0])

    def test_unknown_tool_denied(self):
        self.assertFalse(router.execute_tool('powershell', {'command': 'whoami'})['success'])

    def test_tool_failure_propagates(self):
        self.function.return_value = {'success': False, 'error': 'missing'}
        result = router.execute_tool('probe', {'name': 'a'}, confirm=lambda *a: True)
        self.assertFalse(result['success'])
        self.assertEqual(result['error'], 'missing')

    def test_exception_is_contained(self):
        self.function.side_effect = RuntimeError('offline')
        self.assertFalse(router.execute_tool('probe', {'name': 'a'}, confirm=lambda *a: True)['success'])

    def test_schema_matches_registry(self):
        self.assertEqual({t['function']['name'] for t in build_tools_schema()}, set(TOOL_REGISTRY))

    def test_bad_model_output_does_not_execute(self):
        for output in ['oops', '[]', '{"type":"unknown"}']:
            self.assertFalse(parse_llm_response(output)['success'])

    def test_agent_does_not_accept_model_confirmation(self):
        output = json.dumps({'type': 'tool_call', 'tool': 'probe', 'arguments': {'name': 'a', 'confirmed': True}})
        with patch('brain.agent.ask_llm', return_value=output):
            self.assertFalse(run_agent('test')['success'])
        self.function.assert_not_called()

    def test_agent_propagates_tool_failure(self):
        output = json.dumps({'type': 'tool_call', 'tool': 'probe', 'arguments': {'name': 'a'}})
        self.function.return_value = {'success': False, 'error': 'missing'}
        with patch('brain.agent.ask_llm', return_value=output):
            result = run_agent('test', confirm=lambda *a: True)
        self.assertFalse(result['success'])
        self.assertEqual(result['response'], 'missing')

    def test_model_offline(self):
        with patch('brain.agent.ask_llm', side_effect=ConnectionError('offline')):
            self.assertFalse(run_agent('test')['success'])


if __name__ == '__main__':
    unittest.main()
